import requests
import feedparser
import json
from datetime import datetime, timedelta
import os
import re
from urllib.parse import quote

# تنظیمات از Environment Variables
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID')

# لیست آزمایشگاه‌های هدف
TARGET_AFFILIATIONS = [
    'Tsinghua University', 'Stanford University', 
    'UC Berkeley', 'Carnegie Mellon University',
    'DeepMind', 'OpenAI', 'Anthropic', 'Meta AI'
]

def fetch_arxiv_papers(max_results=100):
    """دریافت مقالات جدید از arXiv"""
    query = ' OR '.join([f'all:"{aff}"' for aff in TARGET_AFFILIATIONS])
    url = f'http://export.arxiv.org/api/query?search_query={quote(query)}&start=0&max_results={max_results}&sortBy=submittedDate&sortOrder=descending'
    
    response = requests.get(url)
    feed = feedparser.parse(response.text)
    
    papers = []
    for entry in feed.entries:
        # فیلتر بر اساس تاریخ (فقط ۴۸ ساعت گذشته)
        published = datetime.strptime(entry.published[:10], '%Y-%m-%d')
        if datetime.now() - published > timedelta(days=2):
            continue
        
        # استخراج لینک GitHub از abstract یا description
        github_links = re.findall(r'github\.com/[\w\-]+/[\w\-]+', entry.summary)
        
        paper = {
            'title': entry.title,
            'authors': [author.name for author in entry.authors],
            'summary': entry.summary[:500],
            'link': entry.link,
            'github_links': list(set(github_links)),
            'published': entry.published
        }
        papers.append(paper)
    
    return papers

def check_github_stars(repo_url):
    """بررسی تعداد ستاره‌های یک repository"""
    try:
        repo_path = repo_url.replace('github.com/', '')
        api_url = f'https://api.github.com/repos/{repo_path}'
        
        # GitHub API محدودیت دارد، بدون token فقط ۶۰ درخواست در ساعت
        response = requests.get(api_url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            return data.get('stargazers_count', 0)
        return 0
    except:
        return 0

def filter_papers(papers):
    """فیلتر کردن مقالات با کیفیت بالا"""
    filtered = []
    
    for paper in papers:
        # فقط مقالاتی که حداقل یک لینک GitHub دارند
        if not paper['github_links']:
            continue
        
        # بررسی ستاره‌های GitHub
        max_stars = 0
        best_repo = None
        for repo_url in paper['github_links']:
            stars = check_github_stars(repo_url)
            if stars > max_stars:
                max_stars = stars
                best_repo = repo_url
        
        # فقط مقالاتی که کد آن‌ها بیش از ۲۰ ستاره دارد
        if max_stars >= 20:
            paper['github_stars'] = max_stars
            paper['best_repo'] = best_repo
            filtered.append(paper)
    
    # مرتب‌سازی بر اساس تعداد ستاره
    filtered.sort(key=lambda x: x['github_stars'], reverse=True)
    return filtered[:3]  # فقط ۳ مقاله برتر

def format_telegram_message(papers):
    """فرمت کردن پیام برای تلگرام"""
    if not papers:
        return "📭 امروز مقاله‌ای با کیفیت بالا پیدا نشد."
    
    message = f"📚 *گزارش روزانه AI Research* - {datetime.now().strftime('%Y-%m-%d')}\n\n"
    
    for i, paper in enumerate(papers, 1):
        message += f"*{i}. {paper['title']}*\n"
        message += f"👥 Authors: {', '.join(paper['authors'][:3])}{'...' if len(paper['authors']) > 3 else ''}\n"
        message += f"⭐ GitHub Stars: {paper['github_stars']}\n"
        message += f"🔗 Paper: {paper['link']}\n"
        message += f"💻 Code: {paper['best_repo']}\n"
        message += f"📝 {paper['summary'][:200]}...\n\n"
        message += "─" * 30 + "\n\n"
    
    return message

def send_to_telegram(message):
    """ارسال پیام به تلگرام"""
    url = f'https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage'
    
    data = {
        'chat_id': TELEGRAM_CHAT_ID,
        'text': message,
        'parse_mode': 'Markdown',
        'disable_web_page_preview': True
    }
    
    response = requests.post(url, data=data)
    if response.status_code != 200:
        print(f"Error sending message: {response.text}")
    else:
        print("Message sent successfully!")

def main():
    print(f"Starting daily AI research scan at {datetime.now()}")
    
    # دریافت مقالات
    papers = fetch_arxiv_papers(max_results=100)
    print(f"Found {len(papers)} papers from target institutions")
    
    # فیلتر کردن
    filtered = filter_papers(papers)
    print(f"Filtered down to {len(filtered)} high-quality papers")
    
    # فرمت و ارسال
    message = format_telegram_message(filtered)
    send_to_telegram(message)

if __name__ == "__main__":
    main()
