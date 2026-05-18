"""Text preprocessing for BM25 retrieval — fullwidth→halfwidth, lowercase,
domain dictionary loading, tourism-aware stopwords, and rule-based query expansion."""

import re
from typing import Dict, List, Set

# ── Hangzhou tourism domain dictionary (must load before jieba tokenization) ──

DOMAIN_WORDS: list[str] = [
    "西湖", "西湖景区", "西湖十景", "断桥残雪", "苏堤春晓", "雷峰夕照",
    "雷峰塔", "皇妃塔", "断桥", "苏堤", "白堤", "杨公堤", "赵公堤",
    "灵隐寺", "云林禅寺", "飞来峰", "永福寺", "韬光寺",
    "三潭印月", "曲院风荷", "柳浪闻莺", "花港观鱼", "平湖秋月",
    "双峰插云", "南屏晚钟",
    "西溪湿地", "河坊街", "南宋御街", "湖滨步行街",
    "钱塘江", "京杭大运河", "良渚古城遗址",
    "岳王庙", "岳飞", "苏轼", "苏东坡", "白居易",
    "太子湾公园", "九溪烟树", "龙井村", "满觉陇",
    "小河直街", "拱宸桥", "杭州宋城", "钱江新城", "城市阳台",
    "六和塔", "净慈寺", "虎跑", "玉皇山", "吴山",
    "西湖区", "上城区", "拱墅区", "余杭区", "萧山区", "富阳区", "临安区",
    "杭州", "杭州市",
]

# ── Stopwords: only remove truly meaningless particles ──

STOPWORDS: set[str] = {
    "的", "了", "呢", "吗", "啊", "吧", "嘛", "哦", "嗯", "呀",
    "请问", "一下", "请", "帮我", "一个", "一些", "这个", "那个",
    "是", "在", "有", "和", "与", "或", "及",
    "什么", "怎么", "为什么", "哪里", "哪个", "怎样",
    "可以", "能够", "应该", "需要", "想要",
    "我", "你", "他", "她", "它", "我们", "你们", "他们",
    "这", "那", "这些", "那些", "这里", "那里",
    "很", "非常", "比较", "特别", "有点",
}

# ── Fullwidth → halfwidth table ──

_FULLWIDTH_MAP: dict[int, int] = {}
for _fc in range(0xFF01, 0xFF5F):
    _FULLWIDTH_MAP[_fc] = _fc - 0xFEE0
_FULLWIDTH_MAP[0x3000] = 0x20  # ideographic space → regular space


def preprocess_text(text: str) -> str:
    """Normalize text before tokenization: fullwidth→halfwidth, lowercase, trim whitespace."""
    if not text:
        return ""
    # Fullwidth → halfwidth
    result = text.translate(_FULLWIDTH_MAP)
    # Lowercase English
    result = result.lower()
    # Collapse whitespace
    result = re.sub(r"\s+", " ", result)
    return result.strip()


def tokenize(text: str) -> list[str]:
    """Tokenize with jieba, applying domain dictionary and stopwords."""
    import jieba
    text = preprocess_text(text)
    if not text:
        return []

    # Add domain words (idempotent — jieba ignores duplicates)
    for word in DOMAIN_WORDS:
        jieba.add_word(word)

    tokens = jieba.lcut(text)
    # Filter: remove stopwords and single-char non-Chinese tokens
    result: list[str] = []
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        if token in STOPWORDS:
            continue
        if len(token) == 1:
            # Keep single Chinese chars (meaningful), drop single Latin/punctuation
            if not ("一" <= token <= "鿿"):
                continue
        result.append(token)
    return result


# ── Query expansion (rule-based, no LLM) ──

_QUERY_EXPANSION: dict[str, list[str]] = {
    "晚上": ["夜晚", "夜间", "夜游", "夜景"],
    "附近": ["周边", "邻近"],
    "一日游": ["路线", "行程", "游览顺序"],
    "情侣": ["约会", "拍照", "浪漫"],
    "亲子": ["儿童", "家庭", "适合孩子"],
    "门票": ["票价", "收费", "免费"],
    "开放时间": ["营业时间", "开放", "闭馆"],
    "交通": ["地铁", "公交", "怎么去"],
    "美食": ["餐厅", "小吃", "特色菜"],
    "拍照": ["打卡", "出片", "摄影"],
    "好玩": ["有趣", "值得去", "热门"],
    "经典": ["著名", "知名", "必去"],
    "免费": ["不收门票", "免费参观"],
    "古城": ["古镇", "老街", "历史街区"],
    "夜景": ["灯光秀", "夜游", "夜晚"],
    "文化": ["历史", "传统", "人文"],
}


def expand_query(original: str) -> str:
    """Rule-based query expansion. Adds up to 3 synonyms per matched keyword.
    Returns original query with expanded terms appended."""
    if not original:
        return original

    added: set[str] = set()
    expanded_parts: list[str] = [original]

    for keyword, expansions in _QUERY_EXPANSION.items():
        if keyword in original:
            for exp in expansions[:3]:
                if exp not in original and exp not in added:
                    added.add(exp)
                    expanded_parts.append(exp)
        if len(added) >= 15:  # safety limit
            break

    if len(added) == 0:
        return original
    return original + " " + " ".join(list(added)[:15])
