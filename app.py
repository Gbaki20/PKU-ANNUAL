"""
PKU 食堂年度报告 —— FastAPI Web 应用
启动: uvicorn app:app --host 0.0.0.0 --port 8000
"""
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from services import fetch_card_data, generate_report

app = FastAPI(title="PKU 食堂年度报告")
templates = Jinja2Templates(directory="templates")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """展示输入表单"""
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/report", response_class=HTMLResponse)
async def report(
    account_no: str = Form(...),
    hallticket: str = Form(...),
    session_id: str = Form(...),
    sdate: str = Form("2025-01-01"),
    edate: str = Form("2025-12-31"),
):
    """抓取数据 → 生成报告 → 直接返回 HTML"""
    try:
        df = fetch_card_data(
            account_no=account_no,
            hallticket=hallticket,
            session_id=session_id,
            sdate=sdate,
            edate=edate,
        )
        html = generate_report(df)
        return HTMLResponse(content=html)
    except ValueError as e:
        error_html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>出错了</title>
<style>
body {{ background:#94070A; color:#fff; font-family:'PingFang SC',sans-serif;
       display:flex; justify-content:center; align-items:center; height:100vh; text-align:center; }}
.box {{ background:rgba(0,0,0,0.3); padding:40px 60px; border-radius:20px; }}
h1 {{ color:#D4AF37; margin-bottom:20px; }}
a {{ color:#FFD700; text-decoration:none; }}
a:hover {{ text-decoration:underline; }}
</style></head>
<body><div class="box">
<h1>⚠️ 出错了</h1>
<p>{str(e)}</p>
<p style="margin-top:20px"><a href="/">← 返回重试</a></p>
</div></body></html>"""
        return HTMLResponse(content=error_html, status_code=400)
    except Exception as e:
        error_html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>服务器错误</title>
<style>
body {{ background:#94070A; color:#fff; font-family:'PingFang SC',sans-serif;
       display:flex; justify-content:center; align-items:center; height:100vh; text-align:center; }}
.box {{ background:rgba(0,0,0,0.3); padding:40px 60px; border-radius:20px; }}
h1 {{ color:#FF7676; margin-bottom:20px; }}
a {{ color:#FFD700; text-decoration:none; }}
</style></head>
<body><div class="box">
<h1>❌ 服务器错误</h1>
<p>{str(e)}</p>
<p style="margin-top:20px"><a href="/">← 返回重试</a></p>
</div></body></html>"""
        return HTMLResponse(content=error_html, status_code=500)
