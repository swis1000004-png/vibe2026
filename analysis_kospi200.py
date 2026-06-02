import re
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

sns.set(style='whitegrid')

WORKDIR = Path(__file__).resolve().parent
CSV = WORKDIR / '코스피200 선물 (F) 선물 과거 데이터 (2).csv'
OUT_PLOT = WORKDIR / '코스피200_close_plot.png'

def clean_volume(x):
    if pd.isna(x):
        return np.nan
    s = str(x).strip()
    s = s.replace(',', '')
    # K 단위 처리
    if s.endswith('K') or s.endswith('k'):
        try:
            return float(s[:-1]) * 1000.0
        except:
            return np.nan
    try:
        return float(s)
    except:
        return np.nan


def clean_percent(x):
    if pd.isna(x):
        return np.nan
    s = str(x).strip().replace('%', '').replace(',', '')
    try:
        return float(s)
    except:
        return np.nan


def main():
    df = pd.read_csv(CSV, encoding='utf-8-sig')

    # 컬럼 이름 트리밍
    df.columns = [c.strip() for c in df.columns]

    # 날짜 공백 제거 후 파싱
    df['날짜'] = df['날짜'].astype(str).str.replace(' ', '')
    df['날짜'] = pd.to_datetime(df['날짜'], format='%Y-%m-%d', errors='coerce')

    # 숫자 포맷 정리: 종가, 시가, 고가, 저가
    price_cols = ['종가','시가','고가','저가']
    for col in price_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.replace(',', '').replace('nan','')
            df[col] = pd.to_numeric(df[col], errors='coerce')

    # 거래량
    if '거래량' in df.columns:
        df['거래량'] = df['거래량'].apply(clean_volume)

    # 변동%
    if '변동 %' in df.columns:
        df['변동 %'] = df['변동 %'].apply(clean_percent)

    # 시간순 정렬(과거 -> 현재)
    df = df.sort_values('날짜').reset_index(drop=True)

    # 누락값 정보
    missing = df.isna().sum()

    # 파생 지표: 일간 수익률, 누적 수익률, 이동평균, 변동성
    df['종가_수익률'] = df['종가'].pct_change()
    df['누적수익률'] = (1 + df['종가_수익률'].fillna(0)).cumprod() - 1

    for w in [5, 20, 50, 200]:
        df[f'ma_{w}'] = df['종가'].rolling(window=w, min_periods=1).mean()
        df[f'vol_{w}'] = df['종가_수익률'].rolling(window=w, min_periods=1).std()

    # 연율화 변동성 (거래일 252 기준)
    df['vol_20_annualized'] = df['종가_수익률'].rolling(window=20, min_periods=1).std() * np.sqrt(252)

    # 요약 통계
    desc = df['종가'].describe()
    returns_desc = df['종가_수익률'].describe()

    # 월별 종가 마지막 값, 월별 평균 거래량
    monthly = df.set_index('날짜').resample('M').agg({'종가':'last','거래량':'mean'})

    # 시각화: 종가 + 이동평균
    plt.figure(figsize=(12,6))
    plt.plot(df['날짜'], df['종가'], label='종가', color='tab:blue')
    for w,color in [(20,'orange'),(50,'green'),(200,'red')]:
        if f'ma_{w}' in df.columns:
            plt.plot(df['날짜'], df[f'ma_{w}'], label=f'MA{w}', color=color, linewidth=0.9)
    plt.title('코스피200 선물 종가 (과거 -> 현재)')
    plt.xlabel('날짜')
    plt.ylabel('종가')
    plt.legend()
    plt.tight_layout()
    plt.savefig(OUT_PLOT)

    # 콘솔 출력(요약)
    print('파일:', CSV.name)
    print('\n결측치 개수:')
    print(missing)
    print('\n종가 요약:')
    print(desc)
    print('\n일간 수익률 요약:')
    print(returns_desc)
    print('\n월별 샘플:')
    print(monthly.tail())
    print('\n시각화 저장:', OUT_PLOT.name)

    # 결과 반환
    return df


if __name__ == '__main__':
    main()
