from alipay import AliPay
from alipay.utils import AliPayConfig
import os
import os
import os
# 强行关闭系统代理，防止 Python 请求被代理软件拦截
os.environ["HTTP_PROXY"] = ""
os.environ["HTTPS_PROXY"] = ""
os.environ["http_proxy"] = ""
os.environ["https_proxy"] = ""
import re
import time
import json
import logging
# 按照 Leader 要求重构的视频库（包含部位、时长、来源）
# 妆教视频库 (R6.1 最终版，9个真实视频)
VIDEO_LIBRARY = {
    "日常清透": [
        {
            "tutorialId": "t_daily_01", "part": "base", "title": "日常清透妆容教程1", "durationSec": 120, 
            "url": "//player.bilibili.com/player.html?bvid=BV12Z5v6nEdb&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        },
        {
            "tutorialId": "t_daily_02", "part": "brow", "title": "日常清透妆容教程2", "durationSec": 150, 
            "url": "//player.bilibili.com/player.html?bvid=BV1hk5k6yE1z&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        },
        {
            "tutorialId": "t_daily_03", "part": "lip", "title": "日常清透妆容教程3", "durationSec": 90, 
            "url": "//player.bilibili.com/player.html?bvid=BV1XvVp69EQu&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        }
    ],
    "通勤": [
        {
            "tutorialId": "t_work_01", "part": "base", "title": "职场通勤妆教1", "durationSec": 180, 
            "url": "//player.bilibili.com/player.html?bvid=BV1TH3uzJEwd&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        },
        {
            "tutorialId": "t_work_02", "part": "brow", "title": "职场通勤妆教2", "durationSec": 120, 
            "url": "//player.bilibili.com/player.html?bvid=BV1yj411d7mm&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        },
        {
            "tutorialId": "t_work_03", "part": "lip", "title": "职场通勤妆教3", "durationSec": 100, 
            "url": "//player.bilibili.com/player.html?bvid=BV166epeCE6k&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        }
    ],
    "聚会": [
        {
            "tutorialId": "t_party_01", "part": "base", "title": "聚会派对妆教1", "durationSec": 150, 
            "url": "//player.bilibili.com/player.html?bvid=BV1PuVozDEbV&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        },
        {
            "tutorialId": "t_party_02", "part": "brow", "title": "聚会派对妆教2", "durationSec": 120, 
            "url": "//player.bilibili.com/player.html?bvid=BV1n34y1F7DV&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        },
        {
            "tutorialId": "t_party_03", "part": "lip", "title": "聚会派对妆教3", "durationSec": 180, 
            "url": "//player.bilibili.com/player.html?bvid=BV1GD4y1W7sQ&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        }
    ],
    # 默认兜底，使用日常清透的第一个
    "default": [
        {
            "tutorialId": "t_def_01", "part": "base", "title": "通用新手妆教", "durationSec": 120, 
            "url": "//player.bilibili.com/player.html?bvid=BV12Z5v6nEdb&page=1", "sourceName": "B站公开视频", "openMode": "iframe"
        }
    ]
}
from enum import Enum
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv
from openai import OpenAI, APITimeoutError
from alipay import AliPay
from alipay.utils import AliPayConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
if not DEEPSEEK_API_KEY:
    raise RuntimeError("启动失败: 缺少 DEEPSEEK_API_KEY。请复制 .env.example 为 .env 并填入密钥。")
from alipay import AliPay
from alipay.utils import AliPayConfig

# ==================== 支付宝沙箱初始化 ====================
# 1. 你的 APPID
ALIPAY_APPID_VAR = "9021000173632030"

# 2. 你的应用私钥
# 注意：千万要注意下面这三行。第一行和第三行是固定的。
# 第二行，请把你支付宝工具里导出的“非Java语言私钥”长串，完整地粘贴在这里，前面不要有任何空格！
RAW_PRIVATE_KEY = """-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEAjM7/USidWhfAzvW9xyXz8bw7Y893Ilg4ck0Qgtw2kGlcJzrI8lhJwvQV+aO0FUMSl2OHkCrwoog8zdI4e2mQOeT363FN02Dx/bVvNqMHi+N73FZutIKQ4MRzOjLdV8axjhQEXQ6KjwpBeUlrqpq57J3vOLBGQqoR3eYMNdOtr6PrGXQYQvjCwD86k+3ari1mxcY+gucXSZrwDe65cdA5SW9NY11qAEDc16YXkHl1T6a7O6qKCjwnKFWWzmC2QY6viEY5aEwp1AtrFreTp/XkhexWJhgijTdkU+REWUUe7M+C/vo/JxGW/itKKbQpuZO7STXOnweTpDqZYMQQDUTLxQIDAQABAoIBAGlLocGfDYwBlz0spu31g6aRjBfnXL9iGVPgLSiuZF85aqArZXlUbFRNEuHLeS8tKQnsc8NrWOcx2cZQHcyr9B5XCs4VvI0FQfDnbHL/FvWU91qdh8uUl6J9RW2P+9VX0A7fCSRNa2/ry2pXbRv2+HHo6KsLpn7TjujQzvCxioB8h6ZFT1sOKBzMPOOC0YyTqQbhG5exb5EZ36NjrcOVDNT/yExr/c3Plp9fVqzmoSedDJ8pO37VURtpHKUJB6SV7xHNAQqDAGN7BJTpEouH5asu98GDH1ksTwELjGqsmLZI87jpI7G7Rwcfuhp8bc38dYvYC36mMQE+vuDzIXbEP0ECgYEAwI4gv1qjF/WWN3xC1mMI8lYx1Lz/8zEk5NBo1GxcAlQrqIf7o8wYY76vsimnghg08f3efImTJ1bpEb9TlOe/eo4S9SWmBKGD+UfLOC8XIp0o/pQ+EsHS8Q1pe1vodK2RJADzlJmosdTzM0Ay8yzV4JZG5DfKzsku9pjzzwoGy3cCgYEAuzQV+LUH1t0btt7WHd8h1apzDXTuX9c4hsh/CQFtcVOkRkQqpI3Z4um1rMwMIXHKm4s+VQDdZzNS/IBv7+KOVMe9Uq4cBGafTkm2PkeBJMQhr74CAfCbfFDJx560UiP9C1IfQYV5pgwD2MKbVGqWjdjj7bYgWqwozdMrbNbqeaMCgYAEoudy9BG9P/KP/3P0iYnrm9uzTaG0D1jeEY6Uns9QVwp+Elgix4VG0Y6VcZ9Q6JhNw1kaEo3ygos2HC89BJ99qfIW6QMoVWNCG1JvVeLuuG4GQzeDaBtWJoaFq97bAFrgTQ2QZGrFbWU1tLQFWu0DbVrjn9xIQlvZIDGuqIUlXQKBgQCom6IKbmqQIHe8vnmVUAo2Wp3jieTFF6BG7UBVyR5citwTmYPa0BRl5t+FsgZe/RFiBQjwIKZJNBXTbI7lPWW6gGhJlp2PbSqgpY1qDJcJmUlJ81X1j1NLpawHii6ZKObZkm6qYeCOKJYyXhzu7E2LlsS7rmT3pcXelAqxreRkBwKBgEoNNJoMfmbmShMib/4gL+4+bzcglw40g9XQXpvveUcQZjaNJAa7WvULQ7rqf5/8Qr2RM/DRcwYkhy2YDN9klm0KzoEpG8q7YmuxG4P1MzSvziIkWt6lxNHsoxayGYAsH4htyX59jvmBQa6SsV5CUDh2p1DNHHLwS1sP0djvICQD
-----END RSA PRIVATE KEY-----"""

# 3. 支付宝公钥
# 注意：第一行和第三行固定。第二行粘贴“沙箱支付宝公钥”长串，前面不要有空格！
RAW_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA13UAQ++5DUuDzwIdAyl+KRB+q5zLpPDtblQtOKQ5p2V9jvy1N3j/7oZLn154UQSspVxFKs1sVKLdBqar8jvJL62I/sbuyIkvqD0Glltkgu3RhVx8mDelO9vCp8OO69pK2y8VlmY+sF5yhIfpHFC5WQ6GhVhOCNRFRcQlGCgiwxjKZnjkQl+L1K+FJo2tf+mqnFWMt1Y79gGFPJfsvjgoAD590GD+02tY4+LXtbjuJgU+40v2Klw9my3hxDmmQFVQhIuh2oPwb7cOk3kNPXiunKsy/FDnCZQpbWA/Q8VBMv1SvpoJIfEuvPhW1UKj10lkwjIgIhy32iGjEIsQDPF/oQIDAQAB
-----END PUBLIC KEY-----"""

# 4. 初始化
alipay_client = AliPay(
    appid=ALIPAY_APPID_VAR,
    app_notify_url="https://brakes-palmer-set-christine.trycloudflare.com/api/pay/alipay_notify",
    app_private_key_string=RAW_PRIVATE_KEY,
    alipay_public_key_string=RAW_PUBLIC_KEY,
    sign_type="RSA2",
    debug=False,
    config=AliPayConfig(timeout=15)
)
# ==============================================================
app = FastAPI(title="衣见 AI Backend Final (V7)")
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://yijian-stylist-dev.app.workbuddy.host",
        "http://127.0.0.1:8898",
        "http://localhost:8898"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

# ================= 限流器 =================
rate_limit_records: Dict[str, List[float]] = {}
LIMIT = 10
WINDOW = 60

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.method == "OPTIONS" or not request.url.path.startswith("/api/recommend"):
        return await call_next(request)
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    if client_ip not in rate_limit_records:
        rate_limit_records[client_ip] = []
    rate_limit_records[client_ip] = [t for t in rate_limit_records[client_ip] if now - t < WINDOW]
    if len(rate_limit_records[client_ip]) >= LIMIT:
        return JSONResponse(status_code=429, content={"detail": "RATE_LIMIT_EXCEEDED"})
    rate_limit_records[client_ip].append(now)
    return await call_next(request)

@app.get("/health")
def health():
    return {"status": "ok", "service": "ai_service"}

# ================= 数据模型与严格校验 =================
class SceneEnum(str, Enum):
    campus = "campus"
    date = "date"
    party = "party"
    travel = "travel"
    work = "work"

class CategoryEnum(str, Enum):
    top = "top"
    pants = "pants"
    skirt = "skirt"
    outerwear = "outerwear"
    shoes = "shoes"
    accessory = "accessory"

def is_valid_hex(color: Any) -> bool:
    if not isinstance(color, str):
        return False
    return bool(re.fullmatch(r'#[0-9a-fA-F]{6}', color))

class ClothItem(BaseModel):
    id: str
    name: str
    category: CategoryEnum
    color: str

    @field_validator('color')
    @classmethod
    def val_color(cls, v):
        if not is_valid_hex(v): raise ValueError('必须是标准 #RRGGBB 格式')
        return v

class MakeupPrefs(BaseModel):
    styles: List[str]
    weather: str
    time: str
    budget: Optional[str] = "中等"
    note: Optional[str] = ""

class BaseRequest(BaseModel):
    schemaVersion: str = Field(default="1.0", pattern="^1\\.0$")
    requestId: str
    sceneId: SceneEnum
    requestedCount: int = Field(default=3, strict=True, ge=1, le=3)

class MakeupRequest(BaseRequest):
    preferences: MakeupPrefs

class OutfitRequest(BaseRequest):
    selectedClothes: List[ClothItem]

# ================= 模型调用安全封装 =================
def call_llm(system_prompt: str, user_prompt: str) -> dict:
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            response_format={"type": "json_object"},
            temperature=0.7
        )
        raw_text = response.choices[0].message.content
        print("\n====== 模型原始返回 ======\n", raw_text, "\n==========================\n")
        return json.loads(raw_text)
        return json.loads(response.choices[0].message.content)
    except APITimeoutError:
        logger.error("LLM API Timeout")
        raise HTTPException(status_code=504, detail="SERVICE_TIMEOUT")
    except Exception as e:
        logger.error(f"LLM Error: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="MODEL_ERROR")

# ================= 妆容接口 =================
@app.post("/api/recommend/makeup")
def recommend_makeup(req: MakeupRequest):
    sys_prompt = """你是一位顶级的明星化妆师，精通全球各种审美流派（韩系清新、欧美时尚、法式复古、甜酷风、轻熟通勤、日系森系、新中式、暗黑风、Cosplay等）。
    请严格根据用户的【场景】和【风格偏好】，设计具有高度针对性的妆容方案。

    必须严格输出符合以下格式的 JSON，绝对不要包含任何 Markdown 代码块（如 ```json），不要输出任何解释性文字。
    要求：
    1. 必须生成至少 1 个具体的方案，严禁返回空的 plans 数组！
    2. 必须根据用户输入的“风格”体现出妆容差异（例如：欧美风要强调截断眼影和挑眉，新中式要强调清透底妆和古典唇色，韩系要强调水光肌）。
    3. 输出结构如下：
    {
    "plans": [
    {
        "id": "1",
        "name": "具体的妆容名称（需带有风格前缀）",
        "tone": "具体的色调",
        "desc": "具体的描述",
        "difficulty": "简单",
        "tip": "具体的化妆小贴士",
        "sceneTip": "具体的场景提示",
        "duration": 15,
        "parts": {
        "base": "底妆（需结合风格说明质感）",
        "brow": "眉妆",
        "blush": "腮红",
        "lip": "唇妆",
        "hair": "发型"
        },
        "products": [
        {
            "n": "产品名",
            "alt": "替代产品"
        }
        ],
        "palette": ["#FFFFFF", "#000000"]
    }
    ]
    }""" 
    user_prompt = f"场景:{req.sceneId.value}, 风格:{req.preferences.styles}, 天气:{req.preferences.weather}, 时间:{req.preferences.time}, 预算:{req.preferences.budget}, 备注:{req.preferences.note}。生成{req.requestedCount}套。"
    
    raw = call_llm(sys_prompt, user_prompt)
    
    if not isinstance(raw, dict):
        raise HTTPException(status_code=400, detail="BAD_MODEL_STRUCTURE: 顶层非对象")
    plans = raw.get("plans")
    if not isinstance(plans, list):
        raise HTTPException(status_code=400, detail="BAD_MODEL_STRUCTURE: plans非列表")
    if not plans:
        raise HTTPException(status_code=400, detail="EMPTY_RESULT")
        
    valid = []
    seen_ids = set()
    seen_parts_hash = set()
    
    str_fields = ["id", "name", "tone", "desc", "difficulty", "tip", "sceneTip"]
    
    for p in plans:
        if not isinstance(p, dict): 
            print("丢弃原因: p不是字典")
            continue
        if not all(isinstance(p.get(k), str) for k in str_fields): 
            print("丢弃原因: 字符串字段缺失或类型不对", p)
            continue
        if type(p.get("duration")) is not int or p["duration"] <= 0: 
            print("丢弃原因: duration不是正整数", p.get("duration"))
            continue
        if p["id"] in seen_ids: 
            print("丢弃原因: id重复", p.get("id"))
            continue
            
        parts = p.get("parts")
        if not isinstance(parts, dict) or not all(isinstance(parts.get(k), str) for k in ["base", "brow", "blush", "lip", "hair"]): 
            print("丢弃原因: parts字段缺失或类型不对", parts)
            continue
            
        parts_str = json.dumps(parts, sort_keys=True)
        if parts_str in seen_parts_hash: 
            print("丢弃原因: parts内容重复")
            continue
            
        products = p.get("products")
        # 这里可能校验了 prod.get("n") 和 prod.get("alt")
        if not isinstance(products, list) or not all(isinstance(prod, dict) and isinstance(prod.get("n"), str) and isinstance(prod.get("alt"), str) for prod in products): 
            print("丢弃原因: products字段格式不对", products)
            continue
            
        # ================= 1. 颜色截断兜底 =================
        palette = p.get("palette")
        valid_palette = []
        if isinstance(palette, list):
            for c in palette:
                if isinstance(c, str) and c.startswith("#") and len(c) == 7:
                    valid_palette.append(c)
                if len(valid_palette) == 2:
                    break
        while len(valid_palette) < 2:
            valid_palette.append("#FFFFFF")
        p["palette"] = valid_palette
        # ===================================================

        
        # ================= 2. 注入视频链接 =================
        user_style = req.preferences.styles[0] if req.preferences.styles else "default"
        matched_tutorials = VIDEO_LIBRARY.get(user_style, VIDEO_LIBRARY["日常清透"])
        
        # 按 R6.1 要求，补全 planName 字段
        final_tutorials = []
        for t in matched_tutorials:
            t_copy = t.copy()
            t_copy["planName"] = p.get("name", "未知方案") # 动态获取当前生成的方案名
            final_tutorials.append(t_copy)
            
        p["tutorials"] = final_tutorials
        p["tutorialMatch"] = "exact" if user_style in VIDEO_LIBRARY else "generic"
        # ===================================================
        # ================= 3. 最后加入列表 =================
        valid.append(p)
        seen_ids.add(p["id"])
        seen_parts_hash.add(parts_str)

        if len(valid) >= req.requestedCount:
            break
        

    if not valid:
        raise HTTPException(status_code=400, detail="EMPTY_RESULT")
        
    return {"schemaVersion": "1.0", "requestId": req.requestId, "source": "ai_service", "data": {"plans": valid}}

# ================= 穿搭接口 =================
@app.post("/api/recommend/outfit")
def recommend_outfit(req: OutfitRequest):
    if not req.selectedClothes:
        raise HTTPException(status_code=400, detail="INVALID_INPUT: 衣物不能为空")

    valid_ids = {c.id for c in req.selectedClothes}
    clothes_desc = [{"id": c.id, "name": c.name, "category": c.category.value, "color": c.color} for c in req.selectedClothes]
    
    sys_prompt = """你是一位拥有敏锐时尚触觉的资深服装造型总监。
        请根据用户的【场景】和【偏好】，并**严格基于**用户提供的“已有衣物”列表，进行科学的穿搭搭配。

        **核心铁律（违反将导致系统崩溃）**：
        1. 绝对、严禁虚构用户没有的衣服！`usedClothingIds` 数组里的每一个 ID，必须且只能从用户提供的衣物列表中提取。
        2. 如果用户提供的衣服不足以凑成完整搭配，必须在 `missing` 数组中明确指出缺少的具体单品（如：白色帆布鞋、通勤手提包），绝不能用虚假衣服填补。
        3. 必须在 `description` 中给出专业的搭配理由，结合色彩理论（如冷暖对比、同色系呼应）和风格特征（如韩系、法式、通勤）。
        4. `palette` 必须且只能输出 2 个最能代表该套穿搭的核心颜色（#RRGGBB 格式）。
        5. 必须输出合法的 JSON 对象，不要包含任何 Markdown 代码块（如 ```json），不要输出任何解释性文字。

        输出结构必须严格如下：
        {
        "plans": [
        {
            "id": "1",
            "name": "具体的搭配方案名称（如：法式慵懒通勤风）",
            "description": "搭配理由（结合色彩、风格和场景进行详细说明）",
            "usedClothingIds": ["必须是用户列表里的真实ID"],
            "missing": ["缺少的单品（如果没有缺少，给空数组[]）"],
            "palette": ["#FFFFFF", "#000000"],
            "topColor": "#FFFFFF",
            "bottomColor": "#000000"
        }
        ]
        }"""
    user_prompt = f"场景:{req.sceneId.value}。已有衣服:{json.dumps(clothes_desc, ensure_ascii=False)}。生成{req.requestedCount}套。"
    
    raw = call_llm(sys_prompt, user_prompt)
    
    if not isinstance(raw, dict):
        raise HTTPException(status_code=400, detail="BAD_MODEL_STRUCTURE: 顶层非对象")
    plans = raw.get("plans")
    if not isinstance(plans, list):
        raise HTTPException(status_code=400, detail="BAD_MODEL_STRUCTURE: plans非列表")
    if not plans:
        raise HTTPException(status_code=400, detail="EMPTY_RESULT")
        
    valid = []
    seen_combinations = set()
    valid = []
    seen_combinations = set()

    for p in plans:
        if not isinstance(p, dict):
            continue
            
        try:
            # 1. 基础字段校验
            if not all(isinstance(p.get(k), str) for k in ["id", "name", "description"]):
                continue

            # 2. 核心校验：检查衣服ID
            used_ids = p.get("usedClothingIds", [])
            if not isinstance(used_ids, list) or not used_ids:
                continue
            
            # 强制将 ID 转成字符串，防止排序报错
            used_ids = [str(uid) for uid in used_ids]
            invalid_ids = [uid for uid in used_ids if uid not in valid_ids]
            if invalid_ids:
                print(f"丢弃原因: 引用了不存在的衣服ID {invalid_ids}")
                continue
            
            # 3. 颜色处理（强行截断，防崩溃）
            palette = p.get("palette")
            if not isinstance(palette, list):
                palette = []
            palette = [c for c in palette if isinstance(c, str) and c.startswith("#")]
            while len(palette) < 2:
                palette.append("#FFFFFF")
            p["palette"] = palette[:2]
            
            # 强制补全颜色字段，防止 KeyError
            if not isinstance(p.get("topColor"), str): p["topColor"] = "#FFFFFF"
            if not isinstance(p.get("bottomColor"), str): p["bottomColor"] = "#FFFFFF"

            # 4. 去重逻辑
            set_key = tuple(sorted(used_ids))
            if set_key in seen_combinations:
                continue
                
            # 5. missing 字段校验
            if not isinstance(p.get("missing"), list):
                p["missing"] = []
            
            # === 所有校验通过，加入合格列表 ===
            valid.append(p)
            seen_combinations.add(set_key)
            
            if len(valid) >= req.requestedCount:
                break
                
        except Exception as e:
            print(f"单条校验发生未知异常跳过: {e}")
            continue

    if not valid:
        raise HTTPException(status_code=400, detail="EMPTY_RESULT")
        
    return {"schemaVersion": "1.0", "requestId": req.requestId, "source": "ai_service", "data": {"plans": valid}}
    # ==================== 支付与会员模块 ====================
import uuid
from datetime import datetime, timedelta
from fastapi import Depends, HTTPException
from pydantic import BaseModel
from database import SessionLocal, Order, Membership, init_db

# 初始化数据库
init_db()

# 获取 DB 会话
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

TEST_USER_ID = "test_user_001"

class CreateOrderReq(BaseModel):
    amount: str = "0.01"

@app.post("/api/pay/create_order")
def create_order(req: CreateOrderReq, db=Depends(get_db)):
    # 生成唯一订单号
    order_id = f"YJ-{uuid.uuid4().hex[:12].upper()}"
    new_order = Order(order_id=order_id, user_id=TEST_USER_ID, amount=req.amount)
    db.add(new_order)
    db.commit()
    return {"code": 200, "msg": "订单创建成功", "data": {"order_id": order_id, "status": "pending"}}

@app.post("/api/pay/mock_success")
def mock_success(order_id: str, db=Depends(get_db)):
    order = db.query(Order).filter(Order.order_id == order_id, Order.user_id == TEST_USER_ID).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    
    # 幂等性防重复处理
    if order.status == "paid":
        return {"code": 200, "msg": "订单已支付，无需重复处理", "data": {"status": "paid"}}

    # 更新订单状态
    order.status = "paid"
    order.payment_mode = "mock"
    
    # 发放权益
    member = db.query(Membership).filter(Membership.user_id == TEST_USER_ID).first()
    now = datetime.now()
    if member:
        # 如果已是会员，在原到期时间上顺延 30 天
        new_expire = member.expire_time + timedelta(days=30)
        member.expire_time = new_expire
        member.updated_at = now
    else:
        # 新会员
        new_expire = now + timedelta(days=30)
        member = Membership(user_id=TEST_USER_ID, start_time=now, expire_time=new_expire, updated_at=now)
        db.add(member)
    
    db.commit()
    return {"code": 200, "msg": "模拟支付成功，会员已发放", "data": {"status": "paid"}}

@app.get("/api/pay/order/{order_id}")
def get_order(order_id: str, db=Depends(get_db)):
    order = db.query(Order).filter(Order.order_id == order_id, Order.user_id == TEST_USER_ID).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return {"code": 200, "data": {"order_id": order.order_id, "status": order.status, "amount": order.amount}}

@app.get("/api/membership/status")
def membership_status(db=Depends(get_db)):
    member = db.query(Membership).filter(Membership.user_id == TEST_USER_ID).first()
    if not member:
        return {"code": 200, "data": {"is_vip": False, "msg": "非会员"}}
    
    is_vip = member.expire_time > datetime.now()
    return {"code": 200, "data": {
        "is_vip": is_vip,
        "start_time": member.start_time.strftime("%Y-%m-%d %H:%M:%S"),
        "expire_time": member.expire_time.strftime("%Y-%m-%d %H:%M:%S")
    }}
# =======================================================
# ==================== 真实支付宝沙箱 ====================
# 初始化支付宝 SDK (沙箱网关)
# ==================== 支付宝沙箱 SDK 初始化 ====================
from alipay import AliPay
from alipay.utils import AliPayConfig

# 1. 你的 APPID (直接写死)
ALIPAY_APPID_VAR = "9021000173632030"

# 2. 你的应用私钥（把 .env 里那长串粘贴到下面这两行中间，不要留空格）
RAW_PRIVATE_KEY = """-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEAjM7/USidWhfAzvW9xyXz8bw7Y893Ilg4ck0Qgtw2kGlcJzrI8lhJwvQV+aO0FUMSl2OHkCrwoog8zdI4e2mQOeT363FN02Dx/bVvNqMHi+N73FZutIKQ4MRzOjLdV8axjhQEXQ6KjwpBeUlrqpq57J3vOLBGQqoR3eYMNdOtr6PrGXQYQvjCwD86k+3ari1mxcY+gucXSZrwDe65cdA5SW9NY11qAEDc16YXkHl1T6a7O6qKCjwnKFWWzmC2QY6viEY5aEwp1AtrFreTp/XkhexWJhgijTdkU+REWUUe7M+C/vo/JxGW/itKKbQpuZO7STXOnweTpDqZYMQQDUTLxQIDAQABAoIBAGlLocGfDYwBlz0spu31g6aRjBfnXL9iGVPgLSiuZF85aqArZXlUbFRNEuHLeS8tKQnsc8NrWOcx2cZQHcyr9B5XCs4VvI0FQfDnbHL/FvWU91qdh8uUl6J9RW2P+9VX0A7fCSRNa2/ry2pXbRv2+HHo6KsLpn7TjujQzvCxioB8h6ZFT1sOKBzMPOOC0YyTqQbhG5exb5EZ36NjrcOVDNT/yExr/c3Plp9fVqzmoSedDJ8pO37VURtpHKUJB6SV7xHNAQqDAGN7BJTpEouH5asu98GDH1ksTwELjGqsmLZI87jpI7G7Rwcfuhp8bc38dYvYC36mMQE+vuDzIXbEP0ECgYEAwI4gv1qjF/WWN3xC1mMI8lYx1Lz/8zEk5NBo1GxcAlQrqIf7o8wYY76vsimnghg08f3efImTJ1bpEb9TlOe/eo4S9SWmBKGD+UfLOC8XIp0o/pQ+EsHS8Q1pe1vodK2RJADzlJmosdTzM0Ay8yzV4JZG5DfKzsku9pjzzwoGy3cCgYEAuzQV+LUH1t0btt7WHd8h1apzDXTuX9c4hsh/CQFtcVOkRkQqpI3Z4um1rMwMIXHKm4s+VQDdZzNS/IBv7+KOVMe9Uq4cBGafTkm2PkeBJMQhr74CAfCbfFDJx560UiP9C1IfQYV5pgwD2MKbVGqWjdjj7bYgWqwozdMrbNbqeaMCgYAEoudy9BG9P/KP/3P0iYnrm9uzTaG0D1jeEY6Uns9QVwp+Elgix4VG0Y6VcZ9Q6JhNw1kaEo3ygos2HC89BJ99qfIW6QMoVWNCG1JvVeLuuG4GQzeDaBtWJoaFq97bAFrgTQ2QZGrFbWU1tLQFWu0DbVrjn9xIQlvZIDGuqIUlXQKBgQCom6IKbmqQIHe8vnmVUAo2Wp3jieTFF6BG7UBVyR5citwTmYPa0BRl5t+FsgZe/RFiBQjwIKZJNBXTbI7lPWW6gGhJlp2PbSqgpY1qDJcJmUlJ81X1j1NLpawHii6ZKObZkm6qYeCOKJYyXhzu7E2LlsS7rmT3pcXelAqxreRkBwKBgEoNNJoMfmbmShMib/4gL+4+bzcglw40g9XQXpvveUcQZjaNJAa7WvULQ7rqf5/8Qr2RM/DRcwYkhy2YDN9klm0KzoEpG8q7YmuxG4P1MzSvziIkWt6lxNHsoxayGYAsH4htyX59jvmBQa6SsV5CUDh2p1DNHHLwS1sP0djvICQD
-----END RSA PRIVATE KEY-----"""

# 3. 你的支付宝公钥（把 .env 里那长串粘贴到下面这两行中间）
RAW_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA13UAQ++5DUuDzwIdAyl+KRB+q5zLpPDtblQtOKQ5p2V9jvy1N3j/7oZLn154UQSspVxFKs1sVKLdBqar8jvJL62I/sbuyIkvqD0Glltkgu3RhVx8mDelO9vCp8OO69pK2y8VlmY+sF5yhIfpHFC5WQ6GhVhOCNRFRcQlGCgiwxjKZnjkQl+L1K+FJo2tf+mqnFWMt1Y79gGFPJfsvjgoAD590GD+02tY4+LXtbjuJgU+40v2Klw9my3hxDmmQFVQhIuh2oPwb7cOk3kNPXiunKsy/FDnCZQpbWA/Q8VBMv1SvpoJIfEuvPhW1UKj10lkwjIgIhy32iGjEIsQDPF/oQIDAQAB
-----END PUBLIC KEY-----"""

# 4. 初始化
alipay = AliPay(
    appid=ALIPAY_APPID_VAR,
    app_notify_url="https://brakes-palmer-set-christine.trycloudflare.com/api/pay/alipay_notify",
    app_private_key_string=RAW_PRIVATE_KEY,
    alipay_public_key_string=RAW_PUBLIC_KEY,
    sign_type="RSA2",
    debug=False,
    config=AliPayConfig(timeout=15)
)
# ==============================================================
alipay = AliPay(
    appid=ALIPAY_APPID_VAR,
    app_notify_url="https://petriarch-letter-travesty.ngrok-free.dev", # 记得换成你的真实域名
    app_private_key_string=RAW_PRIVATE_KEY,
    alipay_public_key_string=RAW_PUBLIC_KEY,
    sign_type="RSA2",
    debug=False,
    config=AliPayConfig(timeout=15)
)

# 沙箱网关地址
SANDBOX_GATEWAY = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"

@app.post("/api/pay/alipay_create")
def alipay_create(order_id: str):
    # 这里应该先查库确认订单存在且状态为 pending
    db = SessionLocal()
    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
        
    order_string = alipay.api_alipay_trade_wap_pay(
        out_trade_no=order.order_id,
        total_amount=str(order.amount),
        subject="衣见AI会员",
        return_url="https://petriarch-letter-travesty.ngrok-free.dev",
        notify_url="https://petriarch-letter-travesty.ngrok-free.dev/api/pay/alipay_notify"
    )
    # 返回给前端用于跳转的表单
    pay_url = SANDBOX_GATEWAY + "?" + order_string
    return {"code": 200, "pay_url": pay_url}

@app.post("/api/pay/alipay_notify")
async def alipay_notify(request: Request):
    form_data = await request.form()
    data = dict(form_data)
    
    # 1. 验签
    signature = data.pop("sign")
    sign_type = data.pop("sign_type")
    success = alipay.verify(data, signature)
    
    if success and data.get("trade_status") in ("TRADE_SUCCESS", "TRADE_FINISHED"):
        # 2. 验签通过，获取订单号
        order_id = data.get("out_trade_no")
        total_amount = data.get("total_amount")
        
        # 3. 查库，防重放
        db = SessionLocal()
        order = db.query(Order).filter(Order.order_id == order_id).first()
        if order and order.status == "pending":
            order.status = "paid"
            order.payment_mode = "alipay_sandbox"
            
            # 发放权益逻辑... (跟之前写的一样)
            member = db.query(Membership).filter(Membership.user_id == order.user_id).first()
            now = datetime.now()
            if member:
                member.expire_time = member.expire_time + timedelta(days=30)
            else:
                member = Membership(user_id=order.user_id, start_time=now, expire_time=now + timedelta(days=30))
                db.add(member)
            db.commit()
            
    return "success" # 告诉支付宝收到通知了，别重发了

@app.get("/api/pay/alipay_query/{order_id}")
def alipay_query(order_id: str):
    # 主动查单
    result = alipay.api_alipay_trade_query(out_trade_no=order_id)
    return {"code": 200, "data": result}