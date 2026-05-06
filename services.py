"""
核心服务：数据抓取 + 报告生成
所有逻辑纯内存操作，不依赖文件 I/O
"""
import requests
import pandas as pd
from io import BytesIO


# ==================== 数据抓取 ====================
def fetch_card_data(
    account_no: str,
    hallticket: str,
    session_id: str,
    sdate: str = "2025-01-01",
    edate: str = "2025-12-31",
    max_pages: int = 50,
) -> pd.DataFrame:
    """
    从北大校园卡系统抓取消费流水，返回 DataFrame。
    失败时抛出 ValueError。
    """
    url = "https://card.pku.edu.cn/Report/GetPersonTrjn"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Cookie": f"ASP.NET_SessionId={session_id}; hallticket={hallticket};",
    }

    all_logs = []
    for page in range(1, max_pages + 1):
        payload = {
            "account": account_no,
            "sdate": sdate,
            "edate": edate,
            "page": page,
            "rows": 30,
        }
        try:
            resp = requests.post(url, data=payload, headers=headers, timeout=8)
        except requests.exceptions.Timeout:
            raise ValueError("连接校园卡服务器超时，请确认是否在校园网环境下")
        except requests.exceptions.ConnectionError:
            raise ValueError("无法连接校园卡服务器，请确认网络连接或是否需要 VPN")
        if resp.status_code != 200:
            raise ValueError(f"请求失败，状态码：{resp.status_code}")
        try:
            data = resp.json()
        except Exception:
            raise ValueError("服务器返回了非 JSON 数据，凭证可能已过期，请重新获取")
        rows = data.get("rows", [])
        if not rows:
            break
        all_logs.extend(rows)

    if not all_logs:
        raise ValueError("未获取到任何数据，请检查凭证是否正确或已过期")

    return pd.DataFrame(all_logs)


# ==================== 报告生成 ====================
def _get_meal(h: int) -> str:
    if 6 <= h < 10:
        return "早饭"
    if 10 <= h < 15:
        return "午饭"
    if 15 <= h < 20:
        return "晚饭"
    return "夜宵"


def _hour_decimal(t) -> float:
    return t.hour + t.minute / 60


def _hour_to_str(h: float) -> str:
    hours = int(h)
    minutes = int(round((h - hours) * 60))
    return f"{hours:02d}:{minutes:02d}"


def generate_report(df: pd.DataFrame) -> str:
    """
    接收原始 DataFrame，返回完整的 HTML 报告字符串。
    """
    # ---------- 数据清洗 ----------
    df = df[df["TRANCODE"] == "15"].copy()
    if df.empty:
        raise ValueError("过滤后无消费记录（TRANCODE=15）")

    df["amount"] = df["TRANAMT"].astype(float).abs()
    df["time"] = pd.to_datetime(df["EFFECTDATE"])
    df["hour"] = df["time"].dt.hour
    df["month"] = df["time"].dt.month
    df["date"] = df["time"].dt.date
    df["place"] = df["MERCNAME"]
    df["meal"] = df["hour"].apply(_get_meal)

    # 按日期+餐次合并
    meal_df = (
        df.groupby(["date", "meal"])
        .agg(
            amount=("amount", "sum"),
            place=("place", lambda x: " + ".join(x.unique())),
            time=("time", "min"),
        )
        .reset_index()
        .sort_values("time", ascending=False)
    )

    meal_df["hour"] = meal_df["time"].dt.hour
    meal_df["month"] = meal_df["time"].dt.month

    # ---------- 统计指标 ----------
    total_sum = f"{meal_df['amount'].sum():.2f}"
    total_count = len(meal_df)
    canteen_count = meal_df["place"].nunique()

    # 月度趋势
    monthly_trend = (
        meal_df.groupby("month")["amount"]
        .sum()
        .reindex(range(1, 13))
        .fillna(0)
        .tolist()
    )

    # 餐次频率
    meal_counts = (
        meal_df["meal"]
        .value_counts()
        .reindex(["早饭", "午饭", "晚饭", "夜宵"])
        .fillna(0)
        .tolist()
    )

    # 时间散点图
    meal_df["hour_dec"] = meal_df["time"].apply(_hour_decimal)
    meal_order = ["早饭", "午饭", "晚饭", "夜宵"]

    time_stats = {}
    for meal in meal_order:
        sub = meal_df[meal_df["meal"] == meal]["hour_dec"]
        if len(sub) > 0:
            time_stats[meal] = {
                "earliest": sub.min(),
                "average": sub.mean(),
                "latest": sub.max(),
            }
        else:
            time_stats[meal] = {"earliest": 0, "average": 0, "latest": 0}

    def _scatter(stat_key):
        items = []
        for i, m in enumerate(meal_order):
            val = time_stats[m][stat_key]
            items.append(f"[{i}, {val:.1f}, {{str: '{_hour_to_str(val)}' }}]")
        return "[" + ", ".join(items) + "]"

    def _scatter_combined():
        items = []
        for i, m in enumerate(meal_order):
            val = time_stats[m]["earliest"]
            e = _hour_to_str(time_stats[m]["earliest"])
            a = _hour_to_str(time_stats[m]["average"])
            l = _hour_to_str(time_stats[m]["latest"])
            items.append(
                f"[{i}, {val:.1f}, {{earliest: '{e}', average: '{a}', latest: '{l}' }}]"
            )
        return "[" + ", ".join(items) + "]"

    scatter_earliest = _scatter_combined()
    scatter_average = _scatter("average")
    scatter_latest = _scatter("latest")

    # ---------- 渲染 HTML ----------
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PKU 食堂年度总结</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body, html {{
            height: 100%; overflow: hidden;
            background: #94070A; font-family: 'PingFang SC', sans-serif;
        }}
        .scroll-container {{
            height: 100vh; overflow-y: scroll;
            scroll-snap-type: y mandatory;
        }}
        section {{
            height: 100vh; width: 100%;
            scroll-snap-align: start;
            display: flex; flex-direction: column; align-items: center; justify-content: center;
            padding: 40px 20px; position: relative;
            background: linear-gradient(135deg, #94070A 0%, #4D0305 100%);
        }}
        .card {{
            width: 100%; max-width: 500px; height: 60vh;
            background: rgba(255,255,255,0.05);
            border: 1px solid rgba(255,255,255,0.1);
            border-radius: 30px; backdrop-filter: blur(15px);
            padding: 30px; position: relative;
        }}
        .title-area {{ text-align: center; margin-bottom: 40px; }}
        .title-area h1 {{
            font-size: 28px; color: #F5F5DC; letter-spacing: 2px;
            margin-bottom: 10px; text-shadow: 0 2px 4px rgba(0,0,0,0.3);
        }}
        .title-area p {{ color: rgba(255,255,255,0.7); font-size: 14px; }}
        .chart {{ width: 100%; height: 100%; }}
        .big-num {{
            font-size: 48px; color: #D4AF37; font-weight: bold; margin: 10px 0;
            text-shadow: 0 0 15px rgba(212,175,55,0.4);
        }}
        .scroll-hint {{
            position: absolute; bottom: 20px; animation: bounce 2s infinite;
            color: rgba(255,255,255,0.4); font-size: 12px;
        }}
        @keyframes bounce {{
            0%,20%,50%,80%,100% {{ transform: translateY(0); }}
            40% {{ transform: translateY(-10px); }}
            60% {{ transform: translateY(-5px); }}
        }}
    </style>
</head>
<body>
<div class="scroll-container">

    <!-- 封面 -->
    <section>
        <div class="title-area">
            <h1>2025 食堂年度总结</h1>
            <p>这一年，感谢每一个温暖你的档口</p>
        </div>
        <div class="card" style="display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;">
            <p style="color:rgba(255,255,255,0.6)">全年总消费</p>
            <div class="big-num">¥{total_sum}</div>
            <p style="color:rgba(255,255,255,0.6);margin-top:20px;">共计就餐次数</p>
            <div class="big-num" style="color:#2EE59D">{total_count}</div>
            <p style="color:rgba(255,255,255,0.4);margin-top:30px;">足迹遍布 {canteen_count} 个窗口</p>
        </div>
        <div class="scroll-hint">向上滑动开启回忆 ↓</div>
    </section>

    <!-- 趋势 -->
    <section>
        <div class="title-area"><h1>味觉的波峰</h1><p>每一个忙碌的月份，都有食堂的灯火在守候</p></div>
        <div class="card"><div id="trend" class="chart"></div></div>
    </section>

    <!-- 频率 -->
    <section>
        <div class="title-area"><h1>饱腹的频率</h1><p>一日三餐，或是深夜慰藉，哪一时刻最让你牵挂？</p></div>
        <div class="card"><div id="freq" class="chart"></div></div>
    </section>

    <!-- 时间 -->
    <section>
        <div class="title-area"><h1>时空的刻度</h1><p>你在园子里的昼夜更替，藏在每一次刷卡的瞬间</p></div>
        <div class="card"><div id="time" class="chart"></div></div>
    </section>

</div>

<script>
    const colors = ['#D4AF37','#FFD700','#F5F5DC','#FF7676'];

    // 趋势
    var trendChart = echarts.init(document.getElementById('trend'));
    trendChart.setOption({{
        xAxis: {{
            type:'category',
            data:['1月','2月','3月','4月','5月','6月','7月','8月','9月','10月','11月','12月'],
            axisLine:{{show:false}},
            axisLabel:{{color:'rgba(255,255,255,0.6)',fontSize:12}}
        }},
        yAxis:{{show:false}},
        series:[{{
            data:{monthly_trend}, type:'line', smooth:true, symbol:'none',
            lineStyle:{{width:4,color:'#D4AF37',shadowColor:'rgba(0,0,0,0.4)',shadowBlur:10}},
            areaStyle:{{color:new echarts.graphic.LinearGradient(0,0,0,1,[
                {{offset:0,color:'rgba(212,175,55,0.4)'}},{{offset:1,color:'transparent'}}
            ])}}
        }}]
    }});

    // 频率
    var freqChart = echarts.init(document.getElementById('freq'));
    freqChart.setOption({{
        xAxis:{{type:'category',data:['早饭','午饭','晚饭','夜宵'],axisLine:{{show:false}},axisLabel:{{color:'rgba(255,255,255,0.6)'}}}},
        yAxis:{{show:false}},
        series:[{{
            data:{meal_counts}, type:'bar', barWidth:'40%',
            itemStyle:{{borderRadius:[15,15,0,0],color:(p)=>colors[p.dataIndex]}}
        }}]
    }});

    // 时间散点
    var timeChart = echarts.init(document.getElementById('time'));
    const tc = {{earliest:'#FFF9C4',average:'#D4AF37',latest:'#FF8F00'}};
    const hiddenLabel = {{show:false}};
    const combinedLabel = (color) => ({{
        show:true, position:'right', distance:10,
        backgroundColor:'rgba(0,0,0,0.3)', borderColor:color,
        borderWidth:1, borderRadius:4, padding:[6,10],
        color:'#FFFFFF', fontSize:11, lineHeight:18,
        formatter:function(params){{
            var d=params.data[2];
            return d.earliest+' ~ '+d.latest+'\\n均 '+d.average;
        }}
    }});
    timeChart.setOption({{
        legend:{{data:['最早','平均','最晚'],bottom:'5%',textStyle:{{color:'rgba(255,255,255,0.7)'}},icon:'circle'}},
        grid:{{top:'15%',left:'10%',right:'25%',bottom:'15%',containLabel:true}},
        xAxis:{{type:'category',data:['早饭','午饭','晚饭','夜宵'],axisLine:{{show:false}},axisTick:{{show:false}},axisLabel:{{color:'#FFF',fontSize:14,margin:20}}}},
        yAxis:{{type:'value',min:6,max:24,interval:3,splitLine:{{lineStyle:{{color:'rgba(255,255,255,0.05)'}}}},axisLabel:{{color:'rgba(255,255,255,0.5)',formatter:'{{value}}:00'}}}},
        series:[
            {{name:'最早',type:'scatter',symbolSize:12,itemStyle:{{color:tc.earliest,shadowBlur:10,shadowColor:tc.earliest}},label:combinedLabel(tc.earliest),data:{scatter_earliest}}},
            {{name:'平均',type:'scatter',symbolSize:12,itemStyle:{{color:tc.average,shadowBlur:10,shadowColor:tc.average}},label:hiddenLabel,data:{scatter_average}}},
            {{name:'最晚',type:'scatter',symbolSize:12,itemStyle:{{color:tc.latest,shadowBlur:10,shadowColor:tc.latest}},label:hiddenLabel,data:{scatter_latest}}}
        ]
    }});

    window.onresize = function(){{ trendChart.resize(); freqChart.resize(); timeChart.resize(); }};
</script>
</body>
</html>"""
    return html
