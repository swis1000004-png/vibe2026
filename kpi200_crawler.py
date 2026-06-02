import re
import sys
import json
import time
from typing import List, Dict, Optional
from urllib.parse import urlparse, parse_qs, urlunparse, urlencode, urljoin

import requests
from bs4 import BeautifulSoup


DEFAULT_URL = "https://finance.naver.com/sise/entryJongmok.naver?type=KPI200&page=1"


def parse_entry_table(html: str) -> List[Dict]:
    soup = BeautifulSoup(html, "html.parser")
    box = soup.find("div", class_="box_type_m")
    if not box:
        raise RuntimeError("box_type_m를 찾을 수 없습니다.")

    # table with class type_1
    table = box.find("table", class_="type_1")
    if not table:
        raise RuntimeError("type_1 테이블을 찾을 수 없습니다.")

    # extract header text more carefully
    headers = []
    header_row = table.find("tr")
    if header_row:
        for th in header_row.find_all("th"):
            # remove nested span/add_txt and get clean text
            for tag in th.find_all(["span"]):
                if "add_txt" in (tag.get("class") or []):
                    tag.decompose()
            h_text = th.get_text(strip=True)
            headers.append(h_text)

    def clean_num(s: str) -> Optional[float | int | str]:
        """Convert numeric strings to int/float, keep others as-is."""
        if s is None or s == '':
            return None
        # clean: remove commas, zero-width spaces, extra whitespace
        s = s.replace(',', '').replace('\u200b', '').strip()
        if s == '' or s == '-':
            return None
        # percentage
        if '%' in s:
            try:
                val = float(s.replace('%', '').replace('+', '').strip())
                return round(val, 2)
            except Exception:
                return s
        # plain number
        try:
            if '.' in s:
                return float(s)
            return int(s)
        except Exception:
            return s

    # map Korean header to normalized English keys
    header_map = {
        '종목별': 'name',
        '현재가': 'price',
        '전일비': 'change_value',
        '등락률': 'change_rate',
        '거래량': 'volume',
        '거래대금(백만)': 'amount_million',
        '거래대금': 'amount_million',
        '시가총액(억)': 'market_cap_100m',
        '시가총액': 'market_cap_100m'
    }

    results: List[Dict] = []
    # process only rows after header
    data_rows = header_row.find_next_siblings("tr") if header_row else table.find_all("tr")
    for tr in data_rows:
        tds = tr.find_all("td")
        if not tds:
            continue

        # skip blank/divider rows (single td with special classes)
        if len(tds) == 1:
            td_class = tds[0].get("class") or []
            if any(c.startswith("blank_") or c == "division_line" for c in td_class):
                continue

        # remove visually-hidden elements (like '상승'/'하락' spans)
        for td in tds:
            for blind_span in td.find_all("span", class_="blind"):
                blind_span.decompose()

        # extract text from each td
        texts = [td.get_text(strip=True) for td in tds]
        
        # skip rows where all texts are empty
        if all(not t for t in texts):
            continue

        # extract code and name from first column
        first_td = tds[0]
        a = first_td.find("a")
        code = None
        name = None
        if a and a.get("href"):
            href = a["href"]
            m = re.search(r"code=(\d+)", href)
            if m:
                code = m.group(1)
            name = a.get_text(strip=True)

        # build row: map headers to normalized keys
        row: Dict = {}
        for i, val in enumerate(texts):
            if i >= len(headers):
                continue
            raw_header = headers[i]
            h = raw_header.replace('\n', '').replace('\r', '').strip()
            key = header_map.get(h, h)
            
            # convert numbers for known numeric columns
            if key in ('price', 'change_value', 'change_rate', 'volume', 'amount_million', 'market_cap_100m'):
                row[key] = clean_num(val)
            else:
                row[key] = val

        # detect change direction from the 3rd column (전일비)
        if len(tds) >= 3:
            change_td = tds[2]
            em = change_td.find('em')
            if em:
                em_classes = ' '.join(em.get('class') or [])
                if 'bu_pup' in em_classes:
                    row['direction'] = 'up'
                elif 'bu_pdn' in em_classes:
                    row['direction'] = 'down'

        # add code and name
        if code:
            row['code'] = code
        if name:
            row['name'] = name

        results.append(row)

    return results


def set_url_page(url: str, page: int) -> str:
    """기존 URL의 page 쿼리 파라미터를 다음 페이지 숫자로 세련되게 교체합니다."""
    parts = urlparse(url)
    query = parse_qs(parts.query)
    query['page'] = [str(page)]
    new_query = urlencode(query, doseq=True)
    return urlunparse((parts.scheme, parts.netloc, parts.path, parts.params, new_query, parts.fragment))


from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QLineEdit, QLabel, QProgressBar, QStatusBar, QMessageBox, QFileDialog
)
from PyQt5.QtCore import QThread, pyqtSignal, Qt
from PyQt5.QtGui import QFont, QColor


class CrawlerWorker(QThread):
    """
    GUI 프리징을 방지하기 위해 백그라운드에서 크롤링을 수행하는 QThread 작업자 클래스입니다.
    """
    progress = pyqtSignal(int, int)  # (현재 페이지, 총 페이지)
    finished = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            s = requests.Session()
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            
            # 1. 초기 페이지 요청
            resp = s.get(self.url, headers=headers, timeout=10)
            resp.raise_for_status()
            resp.encoding = 'euc-kr'
            
            soup = BeautifulSoup(resp.text, "html.parser")
            box = soup.find("div", class_="box_type_m")
            
            entry_url = self.url
            first_page_html = resp.text
            
            # 지수 메인 페이지일 경우 iframe 추적
            if not box:
                iframe = None
                for f in soup.find_all("iframe"):
                    src = f.get("src", "")
                    if "entryJongmok" in src:
                        iframe = f
                        break
                
                if iframe:
                    src = iframe.get("src")
                    entry_url = urljoin(self.url, src)
                    resp = s.get(entry_url, headers=headers, timeout=10)
                    resp.raise_for_status()
                    resp.encoding = 'euc-kr'
                    first_page_html = resp.text
                    soup = BeautifulSoup(first_page_html, "html.parser")
                else:
                    raise RuntimeError("페이지에서 'box_type_m' 테이블 또는 'entryJongmok' iframe을 찾을 수 없습니다.")
                    
            # 2. 전체 페이지네이션 계산
            total_pages = 1
            navi_table = soup.find("table", class_="Nnavi")
            if navi_table:
                pg_rr = navi_table.find("td", class_="pgRR")
                if pg_rr and pg_rr.find("a"):
                    href = pg_rr.find("a").get("href", "")
                    m = re.search(r"page=(\d+)", href)
                    if m:
                        total_pages = int(m.group(1))
                else:
                    for a in navi_table.find_all("a"):
                        href = a.get("href", "")
                        m = re.search(r"page=(\d+)", href)
                        if m:
                            total_pages = max(total_pages, int(m.group(1)))
                            
            self.progress.emit(1, total_pages)
            results = parse_entry_table(first_page_html)
            
            # 3. 2페이지부터 나머지 수집
            for page in range(2, total_pages + 1):
                next_url = set_url_page(entry_url, page)
                self.progress.emit(page, total_pages)
                time.sleep(0.3)  # 과도한 요청 방지 매너 딜레이
                
                resp = s.get(next_url, headers=headers, timeout=10)
                resp.raise_for_status()
                resp.encoding = 'euc-kr'
                page_results = parse_entry_table(resp.text)
                results.extend(page_results)
                
            self.finished.emit(results)
        except Exception as e:
            self.failed.emit(str(e))


class KOSPI200CrawlerApp(QMainWindow):
    """
    프리미엄 다크 테마가 가미된 실시간 KOSPI 200 편입 종목 크롤링 GUI 프로그램입니다.
    """
    def __init__(self):
        super().__init__()
        self.raw_data = []  # 원본 크롤링 데이터 보관 리스트
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("KOSPI 200 편입 종목 크롤러 (Naver Finance)")
        self.resize(1100, 750)
        
        # 1. 메인 레이아웃 및 센트럴 위젯 설정
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(12)
        
        # 2. 타이틀 & URL 검색 입력 영역
        top_header_layout = QHBoxLayout()
        title_label = QLabel("KOSPI 200 편입 종목 실시간 현황")
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f5c2e7;")
        top_header_layout.addWidget(title_label)
        top_header_layout.addStretch()
        
        url_layout = QHBoxLayout()
        url_label = QLabel("대상 URL:")
        self.url_input = QLineEdit(DEFAULT_URL)
        self.url_input.setPlaceholderText("크롤링할 주가지수 URL을 입력하세요.")
        self.url_input.setMinimumWidth(500)
        
        self.btn_crawl = QPushButton("데이터 수집 시작")
        self.btn_crawl.clicked.connect(self.start_crawling)
        
        url_layout.addWidget(url_label)
        url_layout.addWidget(self.url_input)
        url_layout.addWidget(self.btn_crawl)
        
        # 3. 데이터 필터링 & 액션 영역
        filter_layout = QHBoxLayout()
        
        search_label = QLabel("실시간 종목 필터:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("종목명 또는 종목코드를 입력하세요... (실시간 필터링)")
        self.search_input.textChanged.connect(self.filter_table)
        
        self.btn_export = QPushButton("CSV 내보내기")
        self.btn_export.setStyleSheet("background-color: #a6e3a1; color: #11111b;")
        self.btn_export.clicked.connect(self.export_csv)
        self.btn_export.setEnabled(False)
        
        self.btn_excel = QPushButton("엑셀 저장")
        self.btn_excel.setStyleSheet("background-color: #f9e2af; color: #11111b;")
        self.btn_excel.clicked.connect(self.export_excel)
        self.btn_excel.setEnabled(False)
        
        filter_layout.addWidget(search_label)
        filter_layout.addWidget(self.search_input)
        filter_layout.addWidget(self.btn_export)
        filter_layout.addWidget(self.btn_excel)
        
        # 4. QTableWidget 리스트 출력 영역
        self.table = QTableWidget()
        self.headers = ["순위", "종목명", "종목코드", "현재가(원)", "전일비(원)", "등락률", "거래량(주)", "거래대금(백만)", "시가총액(억)"]
        self.table.setColumnCount(len(self.headers))
        self.table.setHorizontalHeaderLabels(self.headers)
        
        # 테이블 헤더 스타일 및 크기 모드 설정
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)
        
        # 5. 프로그레스바 영역
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        
        # 레이아웃 결합
        main_layout.addLayout(top_header_layout)
        main_layout.addLayout(url_layout)
        main_layout.addLayout(filter_layout)
        main_layout.addWidget(self.table)
        main_layout.addWidget(self.progress_bar)
        
        # 6. 상태 표시줄 설정
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("대기 중... 데이터를 수집하려면 '데이터 수집 시작'을 클릭하십시오.")
        
        # 프리미엄 모던 다크 테마 QSS 적용
        self.apply_dark_theme()

    def apply_dark_theme(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e2e;
            }
            QWidget {
                font-family: 'Malgun Gothic', 'Segoe UI', sans-serif;
                color: #cdd6f4;
            }
            QLabel {
                font-size: 13px;
                font-weight: bold;
            }
            QTableWidget {
                background-color: #181825;
                alternate-background-color: #1e1e2e;
                gridline-color: #313244;
                border: 1px solid #313244;
                border-radius: 8px;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 6px;
            }
            QTableWidget::item:selected {
                background-color: #45475a;
                color: #f5c2e7;
                font-weight: bold;
            }
            QHeaderView::section {
                background-color: #11111b;
                color: #a6adc8;
                padding: 8px;
                border: none;
                border-bottom: 2px solid #313244;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton {
                background-color: #89b4fa;
                color: #11111b;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #b4befe;
            }
            QPushButton:pressed {
                background-color: #74c7ec;
            }
            QPushButton:disabled {
                background-color: #45475a;
                color: #7f849c;
            }
            QLineEdit {
                background-color: #313244;
                border: 1px solid #45475a;
                border-radius: 6px;
                padding: 6px 10px;
                color: #cdd6f4;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 1px solid #89b4fa;
            }
            QProgressBar {
                border: 1px solid #313244;
                border-radius: 6px;
                background-color: #181825;
                text-align: center;
                color: #cdd6f4;
                font-weight: bold;
                height: 20px;
            }
            QProgressBar::chunk {
                background-color: #a6e3a1;
                border-radius: 6px;
            }
            QStatusBar {
                background-color: #11111b;
                color: #a6adc8;
                font-size: 12px;
            }
        """)

    def start_crawling(self):
        target_url = self.url_input.text().strip()
        if not target_url:
            QMessageBox.warning(self, "입력 오류", "대상 URL 주소를 입력하세요.")
            return

        self.btn_crawl.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.btn_excel.setEnabled(False)
        self.search_input.clear()
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_bar.showMessage("크롤링 접속 시작 및 페이지네이션 추적 중...")
        
        # 백그라운드 스레드 생성 및 시작
        self.worker = CrawlerWorker(target_url)
        self.worker.progress.connect(self.update_progress)
        self.worker.finished.connect(self.on_crawling_success)
        self.worker.failed.connect(self.on_crawling_failure)
        self.worker.start()

    def update_progress(self, current, total):
        self.progress_bar.setValue(int((current / total) * 100))
        self.status_bar.showMessage(f"데이터 수집 진행 중: {current} / {total} 페이지 크롤링 완료")

    def on_crawling_success(self, results):
        self.raw_data = results
        self.btn_crawl.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_excel.setEnabled(True)
        self.progress_bar.setVisible(False)
        
        # 테이블 데이터 바인딩
        self.display_data(self.raw_data)
        
        self.status_bar.showMessage(f"성공: KOSPI 200 구성 종목 총 {len(self.raw_data)}개 수집 완료 및 정렬 완료!")
        QMessageBox.information(self, "완료", f"지수 구성 종목 총 {len(self.raw_data)}개의 전체 데이터 수집에 성공하였습니다!")

    def on_crawling_failure(self, error_msg):
        self.btn_crawl.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_bar.showMessage(f"실패: {error_msg}")
        QMessageBox.critical(self, "크롤링 실패", f"데이터 수집 과정 중 에러가 발생하였습니다:\n{error_msg}")

    def display_data(self, data_list):
        self.table.setRowCount(0)
        self.table.setRowCount(len(data_list))
        
        for row_idx, r in enumerate(data_list):
            rank = str(row_idx + 1)
            name = r.get("name") or "N/A"
            code = r.get("code") or "N/A"
            
            # 수치 정보 포맷팅 (콤마 추가)
            price_val = r.get("price")
            price = f"{price_val:,}" if isinstance(price_val, (int, float)) else str(price_val)
            
            direction = r.get("direction")
            change_val = r.get("change_value")
            change_str = f"{change_val:,}" if isinstance(change_val, (int, float)) else str(change_val)
            if direction == 'up':
                change = f"▲ {change_str}"
            elif direction == 'down':
                change = f"▼ {change_str}"
            else:
                change = change_str
                
            rate_val = r.get("change_rate")
            if isinstance(rate_val, (int, float)):
                rate = f"+{rate_val}%" if rate_val > 0 else f"{rate_val}%"
            else:
                rate = str(rate_val)
                
            vol_val = r.get("volume")
            volume = f"{vol_val:,}" if isinstance(vol_val, (int, float)) else str(vol_val)
            
            amt_val = r.get("amount_million")
            amount = f"{amt_val:,}" if isinstance(amt_val, (int, float)) else str(amt_val)
            
            cap_val = r.get("market_cap_100m")
            market_cap = f"{cap_val:,}" if isinstance(cap_val, (int, float)) else str(cap_val)
            
            columns = [rank, name, code, price, change, rate, volume, amount, market_cap]
            
            for col_idx, text in enumerate(columns):
                item = QTableWidgetItem(text)
                
                # 순위, 종목코드 가운데 정렬 / 종목명 좌측 정렬 / 숫자형 정보 우측 정렬
                if col_idx in (0, 2):
                    item.setTextAlignment(Qt.AlignCenter)
                elif col_idx == 1:
                    item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                
                # 상승/하락 등락 정보 컬러 강조 표시 (상승: 연분홍색 #f38ba8, 하락: 연하늘색 #89b4fa)
                if col_idx in (4, 5):
                    if direction == 'up':
                        item.setForeground(QColor("#f38ba8"))
                    elif direction == 'down':
                        item.setForeground(QColor("#89b4fa"))
                        
                self.table.setItem(row_idx, col_idx, item)

    def filter_table(self):
        query = self.search_input.text().strip().lower()
        if not query:
            # 검색어가 비었으면 전체 데이터를 다시 출력
            self.display_data(self.raw_data)
            self.status_bar.showMessage(f"전체 목록 표시 중 (총 {len(self.raw_data)}개 종목)")
            return
            
        filtered = []
        for r in self.raw_data:
            name = (r.get("name") or "").lower()
            code = (r.get("code") or "").lower()
            if query in name or query in code:
                filtered.append(r)
                
        self.display_data(filtered)
        self.status_bar.showMessage(f"필터링 완료: '{query}' 검색 결과 총 {len(filtered)}개 종목 표시 중")

    def export_csv(self):
        if not self.raw_data:
            QMessageBox.warning(self, "경고", "내보낼 데이터가 존재하지 않습니다.")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self, "CSV 파일 저장", "", "CSV Files (*.csv)"
        )
        if not file_path:
            return
            
        try:
            # Raw 데이터를 판다스 데이터프레임으로 변환하여 내보내기
            import pandas as pd
            
            # 사용자용 컬럼 매핑 한글 명칭 부여
            df_data = []
            for idx, r in enumerate(self.raw_data):
                df_data.append({
                    "순위": idx + 1,
                    "종목명": r.get("name"),
                    "종목코드": r.get("code"),
                    "현재가(원)": r.get("price"),
                    "전일비(원)": r.get("change_value"),
                    "등락률": r.get("change_rate"),
                    "거래량(주)": r.get("volume"),
                    "거래대금(백만)": r.get("amount_million"),
                    "시가총액(억)": r.get("market_cap_100m")
                })
            
            df = pd.DataFrame(df_data)
            # utf-8-sig로 저장하여 엑셀 한글 안 깨지게 보장
            df.to_csv(file_path, index=False, encoding='utf-8-sig')
            QMessageBox.information(self, "저장 완료", f"성공적으로 데이터를 CSV 파일로 내보냈습니다:\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "내보내기 에러", f"파일을 저장하는 과정에서 오류가 발생했습니다:\n{str(e)}")

    def export_excel(self):
        if not self.raw_data:
            QMessageBox.warning(self, "경고", "저장할 데이터가 존재하지 않습니다.")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Excel 파일 저장", "", "Excel Files (*.xlsx)"
        )
        if not file_path:
            return
            
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter
            
            wb = Workbook()
            ws = wb.active
            ws.title = "KOSPI 200 구성종목"
            
            # 격자선(Grid lines) 표시 활성화
            ws.views.sheetView[0].showGridLines = True
            
            # 헤더 정보
            headers = ["순위", "종목명", "종목코드", "현재가(원)", "전일비(원)", "등락률", "거래량(주)", "거래대금(백만)", "시가총액(억)"]
            
            # 스타일 설정 (차분하고 깔끔한 파스텔톤 다크그레이 중심 조합)
            title_font = Font(name="맑은 고딕", size=16, bold=True, color="1E1E2E")
            header_font = Font(name="맑은 고딕", size=11, bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="313244", end_color="313244", fill_type="solid")
            
            data_font = Font(name="맑은 고딕", size=10)
            up_font = Font(name="맑은 고딕", size=10, color="D20F39", bold=True)      # 상승 (부드러운 적색)
            down_font = Font(name="맑은 고딕", size=10, color="1E66F5", bold=True)    # 하락 (부드러운 청색)
            
            align_center = Alignment(horizontal="center", vertical="center")
            align_left = Alignment(horizontal="left", vertical="center")
            align_right = Alignment(horizontal="right", vertical="center")
            
            thin_border = Border(
                left=Side(style='thin', color='E0E0E0'),
                right=Side(style='thin', color='E0E0E0'),
                top=Side(style='thin', color='E0E0E0'),
                bottom=Side(style='thin', color='E0E0E0')
            )
            
            # 1. 타이틀 행 세팅
            ws.merge_cells("A1:I1")
            ws["A1"] = "KOSPI 200 지수 편입 구성 종목 리스트"
            ws["A1"].font = title_font
            ws["A1"].alignment = align_left
            ws.row_dimensions[1].height = 40
            
            # 여백 행
            ws.row_dimensions[2].height = 15
            
            # 2. 헤더 행 생성 (3행)
            for col_idx, header_text in enumerate(headers, 1):
                cell = ws.cell(row=3, column=col_idx, value=header_text)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = align_center
                cell.border = thin_border
            ws.row_dimensions[3].height = 28
            
            # 3. 데이터 기록 (4행부터 시작)
            for idx, r in enumerate(self.raw_data):
                row_num = idx + 4
                ws.row_dimensions[row_num].height = 22
                
                rank = idx + 1
                name = r.get("name") or "N/A"
                code = r.get("code") or "N/A"
                price = r.get("price")
                
                direction = r.get("direction")
                change_val = r.get("change_value")
                change_str = f"{change_val:,}" if isinstance(change_val, (int, float)) else str(change_val)
                if direction == 'up':
                    change = f"▲ {change_str}"
                elif direction == 'down':
                    change = f"▼ {change_str}"
                else:
                    change = change_str
                    
                rate = r.get("change_rate")
                # 퍼센트 변환 (엑셀 백분율 서식을 위해 소수로 가공: 0.43% -> 0.0043)
                excel_rate = None
                if isinstance(rate, (int, float)):
                    excel_rate = rate / 100.0
                else:
                    excel_rate = rate
                
                volume = r.get("volume")
                amount = r.get("amount_million")
                market_cap = r.get("market_cap_100m")
                
                row_values = [rank, name, code, price, change, excel_rate, volume, amount, market_cap]
                
                for col_idx, val in enumerate(row_values, 1):
                    cell = ws.cell(row=row_num, column=col_idx, value=val)
                    cell.font = data_font
                    cell.border = thin_border
                    
                    # 수치 타입 정렬 및 넘버 포맷 규칙 지정
                    if col_idx == 1: # 순위
                        cell.alignment = align_center
                        cell.number_format = '#,##0'
                    elif col_idx == 2: # 종목명
                        cell.alignment = align_left
                    elif col_idx == 3: # 종목코드
                        cell.alignment = align_center
                        cell.number_format = '@' # 텍스트 서식 (앞자리 0 잘림 현상 방지)
                    elif col_idx == 4: # 현재가
                        cell.alignment = align_right
                        cell.number_format = '#,##0'
                    elif col_idx == 5: # 전일비
                        cell.alignment = align_right
                        if direction == 'up':
                            cell.font = up_font
                        elif direction == 'down':
                            cell.font = down_font
                    elif col_idx == 6: # 등락률
                        cell.alignment = align_right
                        if isinstance(val, (int, float)):
                            cell.number_format = '+0.00%;-0.00%;0.00%'
                        if direction == 'up':
                            cell.font = up_font
                        elif direction == 'down':
                            cell.font = down_font
                    elif col_idx in (7, 8, 9): # 거래량, 거래대금, 시가총액
                        cell.alignment = align_right
                        cell.number_format = '#,##0'
                        
            # 4. 컬럼 가로폭 최적화 자동 맞춤
            for col in ws.columns:
                max_len = 0
                col_letter = get_column_letter(col[0].column)
                for cell in col:
                    if cell.row < 3: # 타이틀 영역 제외
                        continue
                    val_str = str(cell.value or '')
                    # CJK 문자는 2칸으로 계산
                    val_len = sum(2 if ord(c) > 0x7F else 1 for c in val_str)
                    max_len = max(max_len, val_len)
                
                ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
                
            wb.save(file_path)
            QMessageBox.information(self, "저장 완료", f"성공적으로 데이터를 Excel 파일로 저장했습니다:\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "엑셀 저장 에러", f"파일을 저장하는 과정에서 오류가 발생했습니다:\n{str(e)}")


if __name__ == "__main__":
    # PyQt5 GUI 애플리케이션 시작
    app = QApplication(sys.argv)
    window = KOSPI200CrawlerApp()
    window.show()
    sys.exit(app.exec_())

