import argparse
from pathlib import Path
import re
import pandas as pd
import matplotlib.pyplot as plt


def find_column(df, candidates):
    cols = list(df.columns)
    for c in candidates:
        for col in cols:
            if c in str(col):
                return col
    # fallback: return first column that contains a 4-digit year or numeric-looking header
    for col in cols:
        if any(ch.isdigit() for ch in str(col)):
            return col
    return cols[0]


def main():
    parser = argparse.ArgumentParser(description='Analyze birth counts 1970-2024')
    parser.add_argument('--input', '-i', default='출생아수__합계출산율__자연증가_등_20260602141757.xlsx', help='입력 엑셀 파일 경로')
    parser.add_argument('--sheet', '-s', default=None, help='시트 이름 또는 인덱스 (옵션)')
    parser.add_argument('--transpose', action='store_true', help='엑셀을 읽은 뒤 행/열을 전치(transpose)해서 처리합니다')
    parser.add_argument('--output', '-o', default='births_1970_2024.png', help='저장할 그래프 파일명')
    parser.add_argument('--save-cleaned', default='cleaned_births.csv', help='정리된 CSV 저장 경로')
    args = parser.parse_args()

    path = Path(args.input)
    if not path.exists():
        print(f'파일을 찾을 수 없습니다: {path}. 현재 폴더에 파일을 두거나 --input으로 경로를 지정하세요.')
        return

    # 읽기
    try:
        df = pd.read_excel(path, sheet_name=args.sheet)
    except Exception as e:
        print('엑셀 파일 로드 실패:', e)
        return

    # pandas.read_excel(..., sheet_name=None) returns dict of DataFrames
    if isinstance(df, dict):
        first_sheet_name = list(df.keys())[0]
        print(f'여러 시트가 있어 첫번째 시트 사용: {first_sheet_name}')
        df = df[first_sheet_name]

    if args.transpose:
        # 안정적인 전치 처리: 기본적으로 단순 전치 후 첫 컬럼을 'year'로 사용
        df = df.transpose().reset_index()
        # 첫 컬럼명(기존의 열 이름)이 연도열인지 확인하고 이름을 'year'로 변경
        first_col = df.columns[0]
        df = df.rename(columns={first_col: 'year'})
        # 나머지 컬럼들이 여러 메트릭을 담고 있으면 melt로 long 형식으로 변환
        other_cols = [c for c in df.columns if c != 'year']
        if len(other_cols) == 1:
            # 단일 메트릭 컬럼이 있으면 그대로 사용
            print('전치 완료: 첫 컬럼을 year로 사용하고 단일 메트릭 컬럼을 사용합니다.')
        else:
            # 여러 메트릭이면 long 형식으로 변환
            df = df.melt(id_vars='year', value_vars=other_cols, var_name='metric', value_name='births')
            print('전치 완료: 여러 메트릭을 melt하여 long 형식으로 변환했습니다.')

    print('원본 컬럼:', list(df.columns))

    # wide-format(열이 연도들) 감지: 열 이름에 4자리 연도가 다수 존재하면 melt 수행
    year_like_cols = [col for col in df.columns if re.search(r"\b\d{4}\b", str(col))]
    melted = False
    if len(year_like_cols) >= 3:
        id_vars = [c for c in df.columns if c not in year_like_cols]
        id_var = id_vars[0] if id_vars else None
        if id_var:
            print(f'열이 연도로 구성된 wide-format 감지: id_var={id_var}, 연도컬럼수={len(year_like_cols)} - melt 처리합니다.')
            df = df.melt(id_vars=id_var, value_vars=year_like_cols, var_name='year', value_name='births')
        else:
            print('열이 전부 연도형식으로 보입니다 - melt 처리합니다.')
            df = df.melt(var_name='year', value_name='births')
        melted = True

    # 컬럼 추정 (일반 케이스)
    if melted:
        year_col = 'year'
        births_col = 'births'
    else:
        year_col = find_column(df, ['년', '연도', 'Year', '년도'])
        births_col = find_column(df, ['출생아', '출생', '출생아수', '합계', 'birth'])

    print('추정 연도 컬럼:', year_col)
    print('추정 출생아수 컬럼:', births_col)

    # 연도 전처리: '1970년' 같은 문자열에서 연도 추출
    df['__year_raw__'] = df[year_col].astype(str)
    df['year'] = df['__year_raw__'].str.extract(r'(\d{4})')
    df['year'] = pd.to_numeric(df['year'], errors='coerce').astype('Int64')

    # 출생아수 전처리: 숫자에 쉼표나 공백이 있을 수 있음
    df['__births_raw__'] = df[births_col].astype(str)
    df['births'] = df['__births_raw__'].str.replace(',', '').str.replace('\s+', '', regex=True)
    df['births'] = pd.to_numeric(df['births'], errors='coerce')

    # drop rows without year or births
    clean = df.dropna(subset=['year', 'births']).copy()

    # 필터 1970-2024
    clean = clean[(clean['year'] >= 1970) & (clean['year'] <= 2024)]

    if clean.empty:
        print('1970-2024 범위에 해당하는 데이터가 없습니다.')
        return

    clean = clean.sort_values('year')
    clean = clean.drop_duplicates(subset=['year'], keep='first')
    clean = clean.set_index('year')

    # 통계 출력
    births = clean['births']
    print('\n기간 통계 (1970-2024):')
    print('개수:', births.count())
    print('합계:', int(births.sum()))
    print('평균:', float(births.mean()))
    print('중앙값:', float(births.median()))
    print('최솟값:', int(births.min()), '(', births.idxmin(), ')')
    print('최댓값:', int(births.max()), '(', births.idxmax(), ')')

    # 그래프
    plt.style.use('ggplot')
    plt.figure(figsize=(12, 6))
    plt.plot(births.index.astype(int), births.values, marker='o', linewidth=2)
    plt.title('출생아수 (1970-2024)')
    plt.xlabel('연도')
    plt.ylabel('출생아수')
    plt.xticks(range(int(births.index.min()), int(births.index.max()) + 1, 5), rotation=45)
    plt.grid(True, linestyle='--', alpha=0.6)
    plt.tight_layout()
    plt.savefig(args.output)
    print(f'그래프를 저장했습니다: {args.output}')

    # 정리된 CSV 저장
    out = clean[["__year_raw__", "__births_raw__", 'births']].copy()
    out.index.name = 'year'
    out.to_csv(args.save_cleaned)
    print(f'정리된 데이터 저장: {args.save_cleaned}')


if __name__ == '__main__':
    main()
