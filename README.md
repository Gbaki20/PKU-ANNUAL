# PKU-ANNUAL

北京大学校园卡消费数据分析工具，用于生成年度消费报告。

## 环境要求
- Python 3.9+
- 依赖项见 `requirements.txt`

```powershell
pip install -r requirements.txt
```

## 启动服务
```powershell
uvicorn app:app --host 0.0.0.0 --port 8000
```

## 使用方法

启动服务后，访问 [http://localhost:8000](http://localhost:8000)。

> 注意：使用前请确保网络可以访问北京大学校园卡系统，必要时连接校园网或 VPN。

![首页](images/main.png)

依次输入 Account，Hallticket，Session ID 和时间范围即可。

### Account 获取方法
登录 [北京大学校园卡系统](https://card.pku.edu.cn) 后，进入右上角的 `账户管理` 页面，`账号` 一栏中的内容即为 `Account`。
![account](images/account.png)

### Hallticket & Session ID 获取方法

登录 [北京大学校园卡系统](https://card.pku.edu.cn) 后，按 `F12` 打开浏览器开发者工具，切换到 `网络（Network）` 标签页并刷新页面。在请求列表中找到 `GetListByPid`，打开其 `Cookies` 信息，复制以下两个字段的 `Value`：

- `hallticket`：填写到 `Hallticket`。
- `ASP.NET_SessionId`：填写到 `Session ID`。

![other](images/other.png)

> 安全提示：`Hallticket` 和 `ASP.NET_SessionId` 属于敏感凭据，请勿将其上传到 GitHub、截图或分享给他人。使用完成后建议退出登录或刷新凭据。

## 效果展示

![example1](images/example1.png)

![example2](images/example2.png)
