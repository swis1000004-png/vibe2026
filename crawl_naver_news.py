import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import sys
import time
import json
import re

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
}


def get_soup(url, headers=HEADERS, timeout=10):
    resp = requests.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "lxml")


def clean_text(text):
    text = re.sub(r"\r\n|\r", "\n", text)
    text = re.sub(r"\n{2,}", "\n\n", text)
    text = text.strip()
    return text


def extract_article_text(soup, url=None):
    # remove unwanted tags
    for t in soup(["script", "style", "noscript", "iframe", "header", "footer", "aside"]):
        t.decompose()

    selectors = [
        "#articleBodyContents",
        "#articeBody",
        ".article_body",
        ".news_end",
        ".news_end_text",
        "div[id^=article]",
        "article",
        "div[class*='article']",
        "div[class*='content']",
        "div[class*='news']",
        "div[class*='story']",
        "div[class*='Article']",
        "div[id*='content']",
        "main",
    ]

    for sel in selectors:
        el = soup.select_one(sel)
        if el:
            text = el.get_text("\n", True)
            text = clean_text(text)
            if len(text) > 200:
                return text

    # Fallback: choose the largest text block among common containers
    best = ""
    for tag in soup.find_all(["div", "article", "section", "main"]):
        t = tag.get_text("\n", True).strip()
        if len(t) > len(best):
            best = t

    best = clean_text(best)
    if len(best) == 0:
        # last resort: whole page text
        best = clean_text(soup.get_text("\n", True))
    return best


def extract_title(soup):
    og = soup.find("meta", property="og:title")
    if og and og.get("content"):
        return og["content"].strip()
    t = soup.title
    if t:
        return t.get_text().strip()
    h1 = soup.find("h1")
    if h1:
        return h1.get_text().strip()
    return "(제목 없음)"


def find_articles_from_search(soup, base_url):
    """네이버 검색 결과(뉴스 탭)에서 기사 항목을 추출합니다.

    반환: [{"title":..., "url":..., "summary":...}, ...]
    """
    items = []
    seen = set()

    # 우선: 제목 링크 요소를 노출하는 앵커를 찾는다 (data-heatmap-target에 'tit' 포함)
    for a in soup.find_all("a", href=True):
        dh = a.get("data-heatmap-target", "")
        if dh and "tit" in dh:
            href = urljoin(base_url, a["href"])
            if href in seen:
                continue
            title = a.get_text(strip=True)
            # 시놉시스(요약) 또는 본문 미리보기 추출 시도
            summary = ""
            # 같은 뉴스 블록 안에 body 역할의 앵커/요소가 있으면 사용
            parent = a.find_parent()
            if parent:
                body = parent.find(attrs={"data-heatmap-target": lambda v: v and "body" in v})
                if body:
                    summary = body.get_text(" ", True).strip()
                else:
                    # 근처 sibling 검색
                    sib = parent.find_next_sibling()
                    if sib:
                        summary = sib.get_text(" ", True).strip()

            items.append({"title": title, "url": href, "summary": summary})
            seen.add(href)

    # 보수적 fallback: 단순한 a[href] 텍스트 기반 필터
    if not items:
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("http"):
                text = a.get_text(strip=True)
                if len(text) > 20:
                    full = urljoin(base_url, href)
                    if full in seen:
                        continue
                    items.append({"title": text, "url": full, "summary": ""})
                    seen.add(full)

    return items


def crawl(search_url, max_articles=10, delay=1.0):
    print(f"검색 페이지 가져오는 중: {search_url}")
    search_soup = get_soup(search_url)
    links = find_article_links_from_search(search_soup, search_url)
    if not links:
        print("검색 결과에서 기사 링크를 찾지 못했습니다.")
        return []

    results = []
    count = 0
    for link in links:
        if count >= max_articles:
            break
        try:
            print(f"[{count+1}] 기사 가져오는 중: {link}")
            s = get_soup(link)
            title = extract_title(s)
            content = extract_article_text(s, link)
            results.append({"title": title, "url": link, "content": content})
            count += 1
            time.sleep(delay)
        except Exception as e:
            print(f"오류: {e} (url={link})")
            continue
    return results


def main():
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        url = "https://search.naver.com/search.naver?where=nexearch&sm=top_hty&fbm=0&ie=utf8&query=%EB%B0%98%EB%8F%84%EC%B2%B4&ackey=iyb8mivm"

    results = crawl(url, max_articles=10, delay=1.0)
    if results:
        out_file = "crawl_results.json"
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"크롤링 완료. {len(results)}개 기사 저장됨: {out_file}")
    else:
        print("크롤링된 기사 없음")


if __name__ == "__main__":
    main()
