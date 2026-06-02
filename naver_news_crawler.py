import re
import time
import argparse
import urllib.parse
from typing import List, Dict, Optional

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/115.0 Safari/537.36"
}


def parse_search_results(html: str, base_url: Optional[str] = None, max_links: int = 20) -> List[Dict]:
    """네이버 검색 결과(HTML)를 파싱해 기사 링크와 제목, 요약(가능하면)을 반환합니다.

    반환되는 각 항목: {"title": str, "link": str, "summary": Optional[str], "source": Optional[str], "time": Optional[str]}
    """
    soup = BeautifulSoup(html, "html.parser")
    results = []

    # 우선 제목 링크를 가리키는 요소들을 선택
    title_anchors = soup.select('a[data-heatmap-target*=".tit"]')
    if not title_anchors:
        # 대체: 텍스트가 길고 외부 링크(http)인 앵커 수집
        title_anchors = [a for a in soup.find_all('a', href=True) if a.get_text(strip=True) and a['href'].startswith('http')]

    seen = set()
    for a in title_anchors:
        href = a.get('href')
        if not href:
            continue
        link = urllib.parse.urljoin(base_url or '', href)
        if link in seen:
            continue
        seen.add(link)

        title = a.get_text(strip=True)
        # 시도: 같은 기사 블록내에 있는 요약 텍스트 찾기
        summary = None
        source = None
        time_text = None
        # 같은 컨테이너 안에서 .body 역할의 앵커나 span 찾기
        parent = a.find_parent()
        if parent:
            body_a = parent.find('a', attrs={'data-heatmap-target': lambda v: v and '.body' in v})
            if body_a:
                summary = body_a.get_text(strip=True)
            # 출처/시간 찾기
            # 시간 패턴(예: 4시간 전, 5분 전 등)
            time_node = parent.find(string=re.compile(r"\d+시간 전|\d+분 전|\d+일 전"))
            if time_node:
                time_text = time_node.strip()
            # 미디어 출처 텍스트 (짧은 텍스트로 추정)
            src_node = parent.find(lambda tag: tag.name in ['span', 'a', 'div'] and tag.get_text(strip=True) and len(tag.get_text(strip=True)) < 40 and 'http' not in (tag.get('href') or ''))
            if src_node:
                source = src_node.get_text(strip=True)

        results.append({
            'title': title,
            'link': link,
            'summary': summary,
            'source': source,
            'time': time_text,
        })
        if len(results) >= max_links:
            break
    return results


def extract_article_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    selectors = [
        "#articleBodyContents",
        "div#newsEndContents",
        "div#content",
        "div.article_body",
        "div#dic_area",
        "article",
        "div.content"
    ]
    for sel in selectors:
        node = soup.select_one(sel)
        if node:
            ps = node.find_all('p')
            if ps:
                texts = [p.get_text(separator=' ', strip=True) for p in ps if p.get_text(strip=True)]
                joined = ' '.join(texts).strip()
                if joined:
                    return joined
            text = node.get_text(separator=' ', strip=True)
            if text:
                return text

    # fallback: 가장 긴 텍스트 블록 반환
    candidates = soup.find_all(['div', 'article'])
    best = ''
    for c in candidates:
        t = c.get_text(separator=' ', strip=True)
        if len(t) > len(best):
            best = t
    return best.strip()


def fetch_article(url: str, pause: float = 0.3) -> Dict:
    try:
        time.sleep(pause)
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        text = extract_article_text(r.text)
        return {'url': url, 'text': text}
    except Exception as e:
        return {'url': url, 'text': f'ERROR: {e}'}


def crawl_from_search_url(search_url: str, max_articles: int = 5, pause: float = 0.3) -> List[Dict]:
    r = requests.get(search_url, headers=HEADERS, timeout=10)
    r.raise_for_status()
    items = parse_search_results(r.text, base_url=search_url, max_links=max_articles)
    results = []
    for it in items:
        fetched = fetch_article(it['link'], pause=pause)
        results.append({
            'meta': it,
            'article': fetched
        })
    return results


def crawl_from_html(html: str, base_url: Optional[str] = None, max_articles: int = 5, pause: float = 0.3) -> List[Dict]:
    items = parse_search_results(html, base_url=base_url, max_links=max_articles)
    results = []
    for it in items:
        fetched = fetch_article(it['link'], pause=pause)
        results.append({
            'meta': it,
            'article': fetched
        })
    return results


def main():
    parser = argparse.ArgumentParser(description='Naver 뉴스 검색 결과에서 기사 링크 추출하고 본문을 가져옵니다.')
    parser.add_argument('--url', '-u', help='네이버 검색 결과 URL', default='https://search.naver.com/search.naver?query=%EB%B0%98%EB%8F%84%EC%B2%B4')
    parser.add_argument('--html-file', '-f', help='로컬에 저장된 검색 결과 HTML 파일 경로 (옵션)')
    parser.add_argument('--max', '-m', type=int, help='최대 기사 수', default=5)
    parser.add_argument('--pause', type=float, help='요청 간 대기(초)', default=0.3)
    args = parser.parse_args()

    if args.html_file:
        with open(args.html_file, 'r', encoding='utf-8') as fh:
            html = fh.read()
        results = crawl_from_html(html, base_url=args.url, max_articles=args.max, pause=args.pause)
    else:
        results = crawl_from_search_url(args.url, max_articles=args.max, pause=args.pause)

    for i, item in enumerate(results, start=1):
        meta = item['meta']
        art = item['article']
        print(f"--- Article #{i} ---")
        print("Title:", meta.get('title'))
        print("Link:", meta.get('link'))
        if meta.get('source'):
            print("Source:", meta.get('source'))
        if meta.get('time'):
            print("Time:", meta.get('time'))
        text = art.get('text', '')
        if text.startswith('ERROR:'):
            print(text)
        else:
            print('본문(앞 1000자):')
            print(text[:1000])
        print()


if __name__ == '__main__':
    main()
