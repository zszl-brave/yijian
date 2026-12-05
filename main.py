import os
import re
import time
import json
import logging
from enum import Enum
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv
from openai import OpenAI, APITimeoutError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
if not DEEPSEEK_API_KEY:
    raise RuntimeError("启动失败: 缺少 DEEPSEEK_API_KEY。请复制 .env.example 为 .env 并填入密钥。")

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com", timeout=30.0)
app = FastAPI(title="衣见 AI Backend Final (V7)")
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://yijian-stylist-dev.app.workbuddy.host",
        "http://127.0.0.1:8769",
    ],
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
    sys_prompt = """你是一个专业的美妆师。必须严格输出符合以下格式的 JSON，绝对不要包含任何 Markdown 代码块（如 ```json），不要输出任何解释性文字。
    必须生成至少 1 个具体的方案，严禁返回空的 plans 数组！
    结构如下：
    {"plans": [
        {
            "id": "1", 
            "name": "具体的妆容名称", 
            "tone": "具体的色调", 
            "desc": "具体的描述", 
            "difficulty": "简单", 
            "tip": "具体的提示", 
            "sceneTip": "具体的场景提示", 
            "duration": 15, 
            "parts": {"base": "底妆", "brow": "眉妆", "blush": "腮红", "lip": "唇妆", "hair": "发型"}, 
            "products": [{"n": "产品名", "alt": "替代产品"}], 
            "palette": ["#FFFFFF", "#000000"]
        }
    ]}"""    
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
            
        # 如果通过了所有校验，才加入 valid
        valid.append(p)
        seen_ids.add(p["id"])
        seen_parts_hash.add(parts_str)
        palette = p.get("palette")
        if not isinstance(palette, list) or len(palette) != 2 or not all(is_valid_hex(c) for c in palette): continue
        
        seen_ids.add(p["id"])
        seen_parts_hash.add(parts_str)
        valid.append(p)
        if len(valid) >= req.requestedCount: break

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
    
    sys_prompt = """你是搭配师。必须输出 JSON：{"plans": [{"id": "1", "name": "名", "description": "描述", "usedClothingIds": ["id1"], "missing": ["缺少的单品"], "palette": ["#FFFFFF", "#000000"], "topColor": "#FFFFFF", "bottomColor": "#000000"}]}"""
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
    str_fields = ["id", "name", "description"]
    
    for p in plans:
        if not isinstance(p, dict): continue
        if not all(isinstance(p.get(k), str) for k in str_fields): continue
        
        missing = p.get("missing")
        if not isinstance(missing, list) or not all(isinstance(m, str) for m in missing): continue
        
        if not is_valid_hex(p.get("topColor")) or not is_valid_hex(p.get("bottomColor")): continue
        
        palette = p.get("palette")
        if not isinstance(palette, list) or len(palette) != 2 or not all(is_valid_hex(c) for c in palette): continue
        
        uids = p.get("usedClothingIds")
        if not isinstance(uids, list) or not uids or not all(isinstance(x, str) for x in uids): continue
        if len(uids) != len(set(uids)): continue
        if not set(uids).issubset(valid_ids): continue
        
        set_key = frozenset(uids)
        if set_key in seen_combinations: continue
        
        seen_combinations.add(set_key)
        valid.append(p)
        if len(valid) >= req.requestedCount: break

    if not valid:
        raise HTTPException(status_code=400, detail="EMPTY_RESULT")
        
    return {"schemaVersion": "1.0", "requestId": req.requestId, "source": "ai_service", "data": {"plans": valid}}
    import os
import uvicorn

if __name__ == "__main__":
    # 云端平台会动态注入 PORT 环境变量，绝不能写死 8000
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)