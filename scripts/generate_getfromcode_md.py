#!/usr/bin/env python3
"""从 getfromcode API 拉取课程数据并按分类生成 Markdown 资源文件。"""

import json
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

API_URL = "https://www.getfromcode.com/blog/api/"
BASE_URL = "https://www.getfromcode.com/blog"
OUTPUT_DIR = Path(__file__).resolve().parent.parent
PAGE_LIMIT = 100
REQUEST_DELAY = 0.15


def fetch_page(page: int, limit: int) -> dict:
    """拉取指定分页的课程列表。"""
    url = f"{API_URL}?page={page}&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_all_posts() -> list[dict]:
    """分页拉取全部课程数据。"""
    first = fetch_page(1, PAGE_LIMIT)
    if not first.get("success"):
        raise RuntimeError(f"API 请求失败: {first}")

    pagination = first["pagination"]
    total_pages = pagination["totalPages"]
    posts = list(first["data"])
    print(f"共 {pagination['total']} 条，{total_pages} 页")

    for page in range(2, total_pages + 1):
        time.sleep(REQUEST_DELAY)
        try:
            result = fetch_page(page, PAGE_LIMIT)
        except urllib.error.HTTPError as exc:
            print(f"第 {page} 页失败: {exc}，重试中...")
            time.sleep(1)
            result = fetch_page(page, PAGE_LIMIT)

        if result.get("success"):
            posts.extend(result["data"])
        if page % 20 == 0 or page == total_pages:
            print(f"已拉取 {page}/{total_pages} 页，累计 {len(posts)} 条")

    return posts


def parse_provider_title(title: str) -> tuple[str, str]:
    """从标题中解析提供方与课程名。"""
    bracket_match = re.match(r"^【([^】]+)】\s*(.+)$", title)
    if bracket_match:
        return bracket_match.group(1), bracket_match.group(2).strip()

    book_match = re.match(r"^(.+?)《(.+?)》$", title)
    if book_match:
        provider = book_match.group(1).strip()
        course = book_match.group(2).strip()
        return provider, course

    return "getfromcode", title


def build_category_file(category: str, items: list[dict]) -> str:
    """生成单个分类 Markdown 内容。"""
    lines = [
        f"# {category}课程资源",
        "",
        "**注意：** 排名没有优先级，资源随时更新，数据来源：[getfromcode](https://www.getfromcode.com)",
        "",
    ]

    for index, item in enumerate(items, start=1):
        post_id = item["id"]
        title = item["title"].strip()
        provider, course_title = parse_provider_title(title)
        url = f"{BASE_URL}/{post_id}/"
        lines.append(f"{index}. 【{provider}】 [{course_title}]({url})")

    lines.append("")
    return "\n".join(lines)


def sanitize_filename(name: str) -> str:
    """将分类名转为安全文件名。"""
    safe = re.sub(r'[\\/:*?"<>|]', "_", name)
    return f"{safe}课程资源.md"


def main() -> None:
    """主流程：拉取数据并写入 Markdown 文件。"""
    posts = fetch_all_posts()
    grouped: dict[str, list[dict]] = defaultdict(list)

    for post in posts:
        category = post.get("category") or "未分类"
        grouped[category].append(post)

    index_lines = [
        "# getfromcode 课程资源索引",
        "",
        "**注意：** 排名没有优先级，资源随时更新，数据来源：[getfromcode](https://www.getfromcode.com)",
        "",
        f"共 **{len(posts)}** 条资源，**{len(grouped)}** 个分类。",
        "",
    ]

    for category in sorted(grouped.keys()):
        items = grouped[category]
        filename = sanitize_filename(category)
        content = build_category_file(category, items)
        (OUTPUT_DIR / filename).write_text(content, encoding="utf-8")
        index_lines.append(f"- [{category}（{len(items)}）](./{filename})")
        print(f"已生成 {filename}（{len(items)} 条）")

    (OUTPUT_DIR / "getfromcode资源索引.md").write_text(
        "\n".join(index_lines) + "\n", encoding="utf-8"
    )
    print("已生成 getfromcode资源索引.md")


if __name__ == "__main__":
    main()
