# Pygame Snake Game

실행 방법:

1. Python 3.8+ 설치
2. pygame 설치

```bash
pip install pygame
```

3. 게임 실행

```bash
python snake_game.py
```

조작법: 방향키 또는 WASD, 게임오버 후 `R`로 재시작

여러 사과: 기본적으로 필드에 여러 개의 사과가 생성됩니다. `FOOD_COUNT` 값을 `snake_game.py`의 `Settings`에서 변경하여 생성 개수를 조절할 수 있습니다.

추가 변경사항:
- 창 끝은 연결됩니다(좌측 끝에서 우측으로, 위쪽 끝에서 아래쪽으로 이어짐).
- 뱀끼리 부딪히면 일정 시간 멈췄다가 다시 움직입니다(`Settings.STUN_TICKS`로 조절).
