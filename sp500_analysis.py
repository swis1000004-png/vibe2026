import os
import sys
import math
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def read_csv_robust(path):
    encodings = ['utf-8', 'cp949', 'euc-kr', 'latin1']
    for enc in encodings:
        try:
            df = pd.read_csv(path, encoding=enc, engine='python')
            return df
        except Exception:
            continue
    raise UnicodeDecodeError('unable to read file with tried encodings')


def find_close_column(df):
    candidates = [c for c in df.columns if 'close' in c.lower() or '종가' in c.lower() or 'adj' in c.lower()]
    if not candidates:
        return df.columns[-1]
    # prefer exact 'Close' or 'Adj Close'
    for pref in ['Close', 'Adj Close']:
        for c in df.columns:
            if c == pref:
                return c
    return candidates[0]


def main():
    root = os.getcwd()
    filename = 'S&P 500 과거 데이터.csv'
    path = os.path.join(root, filename)
    if not os.path.exists(path):
        print('File not found:', path)
        sys.exit(1)

    df_raw = read_csv_robust(path)
    # try to find date column
    # common formats: 'Date' as first column
    if 'Date' in df_raw.columns:
        date_col = 'Date'
    else:
        date_col = df_raw.columns[0]

    try:
        df_raw[date_col] = pd.to_datetime(df_raw[date_col])
    except Exception:
        df_raw[date_col] = pd.to_datetime(df_raw[date_col], errors='coerce')

    df = df_raw.set_index(date_col).sort_index()

    # find close column and coerce to numeric
    close_col = find_close_column(df)
    df['Close'] = pd.to_numeric(df[close_col], errors='coerce')

    # drop rows without close or without date
    df = df[~df['Close'].isna()]

    # filter date range 2000-01-01 to 2019-12-31
    start = pd.Timestamp('2000-01-01')
    end = pd.Timestamp('2019-12-31')
    df = df.loc[(df.index >= start) & (df.index <= end)].copy()

    if df.empty:
        print('No data in specified range 2000-01-01 to 2019-12-31')
        sys.exit(1)

    close = df['Close']

    # basic summary
    summary = close.describe()

    # daily returns
    returns = close.pct_change().dropna()
    annual_return = (1 + returns).prod() ** (252 / len(returns)) - 1
    annualized_vol = returns.std() * math.sqrt(252)

    # moving averages
    ma50 = close.rolling(window=50, min_periods=1).mean()
    ma200 = close.rolling(window=200, min_periods=1).mean()

    # drawdown
    roll_max = close.cummax()
    drawdown = (close - roll_max) / roll_max
    max_drawdown = drawdown.min()

    # annual returns
    annual = close.resample('Y').last().pct_change().dropna()

    # monthly seasonality (average monthly returns)
    monthly = returns.groupby(returns.index.month).mean()

    # Save summary to text
    out_txt = 'sp500_analysis_summary.txt'
    with open(out_txt, 'w', encoding='utf-8') as f:
        f.write('Summary statistics for Close (2000-01-01 ~ 2019-12-31)\n')
        f.write(str(summary) + '\n\n')
        f.write(f'Annualized return (geometric approx): {annual_return:.6f}\n')
        f.write(f'Annualized volatility: {annualized_vol:.6f}\n')
        f.write(f'Max drawdown: {max_drawdown:.6f}\n\n')
        f.write('Annual returns:\n')
        f.write(annual.to_string() + '\n\n')
        f.write('Average monthly returns (by month number 1-12):\n')
        f.write(monthly.to_string() + '\n')

    # plot close with moving averages
    plt.figure(figsize=(12, 6))
    plt.plot(close.index, close.values, label='Close')
    plt.plot(ma50.index, ma50.values, label='MA50', linewidth=1)
    plt.plot(ma200.index, ma200.values, label='MA200', linewidth=1)
    plt.title('S&P 500 Close (2000-01-01 ~ 2019-12-31)')
    plt.xlabel('Date')
    plt.ylabel('Close')
    plt.legend()
    plt.grid(True)
    out_png = 'sp500_close_2000_2019.png'
    plt.tight_layout()
    plt.savefig(out_png)

    # also save key series to CSV
    export_df = pd.DataFrame({
        'Close': close,
        'MA50': ma50,
        'MA200': ma200,
        'DailyReturn': returns
    })
    export_df.to_csv('sp500_processed_2000_2019.csv', encoding='utf-8')

    # print concise console output
    print('Wrote', out_txt)
    print('Wrote', out_png)
    print('\nQuick stats:\n')
    print(summary)
    print(f'Annualized return (geometric approx): {annual_return:.6f}')
    print(f'Annualized volatility: {annualized_vol:.6f}')
    print(f'Max drawdown: {max_drawdown:.6f}')


if __name__ == '__main__':
    main()
