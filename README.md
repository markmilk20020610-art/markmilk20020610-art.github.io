# Budget Home Coffee — 全自动英文博客（D 盘本地运行）

零成本英文内容站：DeepSeek 写稿 → Python 生成静态站 → GitHub Actions 每周一/三/五 自动出草稿 PR → 你点 Merge 即发布到 GitHub Pages → IndexNow 推送 → 后续接 AdSense / Monetag。

- **品牌名**：Budget Home Coffee（咖啡预算入门站，定位 "Cafe-quality coffee at home, without the $1,000 price tag."）
- **已上线地址（GitHub Pages 用户站根域名，免费）**：https://markmilk20020610-art.github.io/
- **主仓库（现役）**：https://github.com/markmilk20020610-art/markmilk20020610-art.github.io （根域名站点，Pages = workflow 部署）
- **旧仓库（仅做 301/跳转）**：https://github.com/markmilk20020610-art/budgethomecoffee （`/budgethomecoffee/` 自动跳到根域名；原因：AdSense 的「Your site」只接受根域名，不接受带子目录的 URL）
- **免费域名结论（2026-12-15）**：is-a.dev 已撤申请（其条款只收「软件开发相关 + 非商业」站点，咖啡博客不符合，PR #65852 已由我们说明并关闭）
- **域名策略**：先用 GitHub Pages 地址（免费、已收录、IndexNow 正常）；免费通用子域 `eu.org` 可作备选（见下文）；有预算后第一时间买 `budgethomecoffee.com`
- **现金成本**：¥0（GitHub 仓库 + Actions + Pages 全免费；DeepSeek 约 ¥0.02–0.05/篇）
- **运行位置**：全部在 `D:\workbuddy存储\2026-12-15-10-10-13\autoblog\`

## 目录结构

```
autoblog/
├─ config.json            站点配置（品牌、作者、base_url/base_path、AdSense/Monetag、IndexNow key）
├─ keywords.txt           关键词队列（30 个，按内容日历排序；格式：keyword | cluster | intent | title hint）
├─ .env                   DeepSeek API Key（已 gitignore，不会上传）
├─ content/posts/*.json   文章（1 篇示例 + 之后自动生成）
├─ site/static/           样式 style.css、favicon、封面 SVG（covers/）
├─ scripts/
│  ├─ generate.py         DeepSeek 生成文章 + 生成封面 SVG
│  ├─ build.py            零依赖静态站生成器（HTML / sitemap / RSS / robots / 404）
│  ├─ indexnow.py         向 Bing / Yandex 等推送新文章
│  ├─ set_domain.py       切换域名（base_url / base_path / CNAME）
├─ public/                会被复制到站点根目录（CNAME 等）
├─ deploy/is-a.dev.json   申请免费 is-a.dev 子域名的记录文件
├─ .github/workflows/daily.yml   Blog ops：周一/三/五 07:00 UTC 出草稿 PR；合并到 main 即自动部署
├─ run_daily.bat          Windows 本地一键：生成 1 篇 + 构建
├─ preview.bat            本地预览 http://localhost:8080
├─ dist/                  生产构建结果（base_path=/budgethomecoffee）
└─ dist_local/            本地预览构建结果（base_path 为空）
```

## 日常使用（全部在 D 盘）

```bat
cd /d "D:\workbuddy存储\2026-12-15-10-10-13\autoblog"

preview.bat                       :: 本地预览（自动构建 dist_local 并打开浏览器）
run_daily.bat                     :: 生成 1 篇 + 构建 dist

python scripts\generate.py --count 3        :: 一次生成 3 篇
python scripts\generate.py --keyword "cold brew ratio"
python scripts\generate.py --list           :: 查看队列与已写
python scripts\generate.py --dry-run        :: 不调用 API 的管道测试
python scripts\build.py                     :: 生产构建 -> dist/
python scripts\build.py --local             :: 本地构建 -> dist_local/
python scripts\indexnow.py --limit 10       :: 推送新文章到 IndexNow
```

## 第一步：填入 DeepSeek API Key

编辑 `D:\workbuddy存储\2026-12-15-10-10-13\autoblog\.env`：

```
DEEPSEEK_API_KEY=sk-你的key
DEEPSEEK_MODEL=deepseek-chat
```

（也可以直接把 key 发给我，我写进 `.env`，不会提交到 Git。）

## 第二步：发布到 GitHub Pages（免费）

1. 在 GitHub 新建 **public** 仓库：`budgethomecoffee`（不要勾选 README / .gitignore）。
2. 本地推送（已 `git init` 并完成首次提交）：

```bash
cd /d "D:\workbuddy存储\2026-12-15-10-10-13\autoblog"
git remote add origin https://github.com/markmilk20020610-art/budgethomecoffee.git
git push -u origin main
```

3. 仓库 **Settings → Pages → Build and deployment → Source** 选 **GitHub Actions**。
4. 仓库 **Settings → Secrets and variables → Actions → New repository secret**：
   - Name: `DEEPSEEK_API_KEY`
   - Secret: 你的 DeepSeek key
5. 仓库 **Actions → Daily blog publish → Run workflow**：`count` 填 `3` 手动跑一次。
6. 完成后访问：`https://markmilk20020610-art.github.io/`

之后每周一/三/五 北京时间 15:00 自动生成 1 篇草稿并开一个审核 PR（见下文「审核制运营」）。

## 审核制运营（你只负责审核，其余全自动）

工作流 `Blog ops (draft 3x/week + deploy on merge)` 有两个 job：

| Job | 触发 | 做什么 |
|---|---|---|
| `draft` | 每周一/三/五 07:00 UTC（北京 15:00）或手动 Run workflow | 切到 `drafts` 分支 → DeepSeek 按 `keywords.txt` 写 1 篇 → 自动 QA → 提交并推送 → 自动开/更新一个 `drafts → main` 的 PR |
| `deploy` | 有提交进入 `main`（也就是你合并了 PR） | 再跑一次 QA → 构建 → 发布 GitHub Pages → 推送 IndexNow |

你的日常只有一步：**打开仓库的 Pull requests → 看 `Draft for review: YYYY-MM-DD` → 点 Merge pull request**。
- 点 **Merge** = 发布上线（约 1 分钟后站点更新，deploy job 自动跑完）。
- 点 **Close** = 不要这几篇草稿；下一次定时任务会从 `main` 重新开干净的 `drafts` 分支。
- 一个 PR 没合并之前，下一次定时任务会继续往同一个 `drafts` 分支追加新草稿并刷新这个 PR。
- 想临时多写几篇：Actions → Blog ops → Run workflow，`count` 填 1–3。
- 需要人工看什么：标题/内容是否符合定位、有没有事实错误；排版、SEO、内链、FAQ、Schema、sitemap 都由 QA 自动保证（`scripts/check_site.py` 报错即不会提 PR）。

## 第三步（可选）：域名升级（is-a.dev 已放弃，改用 eu.org 或直接买 .com）

**为什么放弃 is-a.dev**：is-a.dev 的 PR 模板要求勾选「网站与软件开发相关」且「非商业用途」。本站在做咖啡内容 + 未来接 AdSense/联盟，两条都不符合，硬勾会被维护者拒；PR #65852 已说明原因并关闭（记录保留在 `deploy/is-a.dev.json`，仅作参考）。

替代路线，按推荐顺序：

1. **先用根域名 github.io**（当前方案）：`https://markmilk20020610-art.github.io/` 完全免费、可被 Google/Bing 收录、IndexNow 正常推送，且 AdSense 注册页的「Your site」能通过校验（它只收根域名，不收 `github.io/budgethomecoffee/` 这种带子目录的地址）。SEO 起步阶段这不是瓶颈。
2. **免费通用子域 `eu.org`**（可选，需等人工审批，可能数周）：`budgethomecoffee.eu.org`。它接受个人/非商业内容站，但不支持 CNAME 直连，需要先把 NS 指到 Cloudflare 免费 DNS，再在 Cloudflare 里加 CNAME → `markmilk20020610-art.github.io`。要做时告诉我，我来配置。
3. **有收入/预算后直接买 `budgethomecoffee.com`**（约 $10/年，Cloudflare/Porkbun 注册）：一步到位，AdSense 审核通过率也更高。切换只需：

```bash
python scripts/set_domain.py --url https://budgethomecoffee.com --cname budgethomecoffee.com
python scripts/build.py
git add -A && git commit -m "chore: switch to budgethomecoffee.com" && git push
```

然后在仓库 Settings → Pages → Custom domain 填 `budgethomecoffee.com` 保存（会读取 `public/CNAME`），并在域名商处加 CNAME/A 记录。

## 第四步：接入广告联盟

过审后改 `config.json` 再 `python scripts/build.py` 即可：

- **Google AdSense**：`"adsense_client": "ca-pub-xxxxxxxxxxxxxxxx"`（自动加脚本 + 生成 `ads.txt`）
- **Monetag**：`"monetag_zone": "1234567"`（自动加 SDK）
- 注意：`*.github.io` / `*.is-a.dev` 这类免费子域名申请 AdSense 通过率不如自有 .com；**Monetag 明确不支持免费托管平台**，所以 Monetag 建议等换成自己的 .com 后再接；GitHub Pages 上先冲 AdSense。
- AdSense 注册时「Your site」填 **`https://markmilk20020610-art.github.io`**（根域名、不带 `/budgethomecoffee/`）；付款国家/地区必须选 **China**（不要留 United States，创建后不能改）；拿到 `ca-pub-...` 后填进 `config.json` 的 `adsense_client`，构建时会自动注入 `adsbygoogle.js` 并在根目录生成 `ads.txt`。

## 内容与 SEO

- 文章结构：H1 由站点生成；正文含 H2/H3、表格、列表、5 个 FAQ（自动生成 FAQPage Schema）、Key takeaways、作者框、相关文章、面包屑。
- 每篇自动生成封面 SVG（品牌色 + 标题），无版权风险；可选填 `PEXELS_API_KEY` 用真实图库（当前脚本默认用 SVG）。
- 站内链接：生成时会把同簇已有文章标题传给 DeepSeek，要求用相对链接 `../slug/` 互链。
- IndexNow key 文件已生成在站点根目录（`c0ffee2026budgetbrew4d7a9e1f3b6c.txt`）。
- 合规页已备齐：About / Contact / Privacy Policy / Disclaimer / Terms / Affiliate Disclosure。

## 当前状态（2026-12-15）

- [x] 品牌与站点：Budget Home Coffee，15 篇英文文章覆盖 6 个内容簇（全部 ≥1100 词、5 FAQ、表格、内链、封面）
- [x] 本地 `.env` 已写入 DeepSeek key；QA 检查 `scripts/check_site.py` 通过（0 错误）
- [x] GitHub 仓库 `budgethomecoffee` 已创建并推送，Pages 已上线
- [x] GitHub Actions Secret `DEEPSEEK_API_KEY` 已添加（2026-12-15）
- [x] is-a.dev PR #65852 已提并按条款说明关闭（is-a.dev 只收软件开发+非商业站，不适合咖啡博客）；域名策略见「第三步」
- [x] 工作流已改为审核制：每周一/三/五 自动出草稿 PR，你 Merge 即发布
- [ ] 用 GSC / Bing Webmaster 验证站点、提交 sitemap（`https://markmilk20020610-art.github.io/sitemap.xml`）
- [ ] 把 `config.json` 的 `contact_email` 改成你常用的邮箱（当前是 GitHub 邮箱）
- [ ] 文章满 20–30 篇后申请 AdSense；同步注册 Payoneer 与 Amazon Associates
- [x] 定时草稿任务：Actions → Blog ops (draft 3x/week + deploy on merge)（周一/三/五 07:00 UTC = 北京 15:00，可手动 Run workflow）；已实测：出稿→QA→自动开/更新审核 PR→合并后 deploy 自动部署
- [x] 2026-12-15 已上线根域名站点：https://markmilk20020610-art.github.io/ （Pages = workflow 部署，QA→build→deploy 全绿）
- [x] 2026-12-15 迁到 GitHub Pages 用户站根域名 `https://markmilk20020610-art.github.io/`（新建仓库 `markmilk20020610-art.github.io`，`base_path=''`），旧 `/budgethomecoffee/` 地址保留跳转；目的：AdSense 注册页只接受根域名。新仓库已配好 Pages(workflow)、Secret、PR 权限，审核 PR 在新仓库 #1；旧仓库 `budgethomecoffee` 已改为纯跳转页（`/budgethomecoffee/*` → 根域名），旧 PR 已关闭并说明
- [x] AdSense 发布商 ID 已拿到：`ca-pub-1061590232879414`，已写入 `config.json` → 全站 `<head>` 注入 `adsbygoogle.js`、根目录生成 `ads.txt`（`google.com, ca-pub-1061590232879414, DIRECT, f08c47fec0942fa0`）并部署
- [ ] AdSense 待用户操作：后台点「验证网站」→「申请审核」；通过后开启 Auto ads 或加广告单元
- [ ] Amazon Associates：用户注册（Amazon.com，站点填根域名，收款用 Payoneer USD 账户）→ 拿到 Tracking ID 发我 → 我加 `amazon_tag` 与带货链接
