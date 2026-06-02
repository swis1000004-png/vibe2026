import pandas as pd
import matplotlib.pyplot as plt

# 데이터 불러오기 (GitHub 공개 CSV)
URL = 'https://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv'
df = pd.read_csv(URL)

# 성별별 생존 비율 계산
rates = df.groupby('Sex')['Survived'].mean() * 100

# 바차트 그리기
fig, ax = plt.subplots(figsize=(6,4))
colors = ['#1f77b4', '#ff7f0e']
rates.plot(kind='bar', color=colors, ax=ax)
ax.set_ylabel('생존 비율 (%)')
ax.set_xlabel('성별')
ax.set_title('타이타닉 성별 생존 비율')

# 막대 위에 퍼센트 라벨 표시
for p in ax.patches:
    height = p.get_height()
    ax.annotate(f'{height:.1f}%', (p.get_x() + p.get_width() / 2, height),
                ha='center', va='bottom')

plt.tight_layout()
output_file = 'survival_by_sex.png'
plt.savefig(output_file)
print('Saved plot to', output_file)
print('\n성별별 생존 비율(%)')
print(rates.round(2).to_string())
