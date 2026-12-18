# Operations | 日常运维

## 一次性设置（仓库所有者）

1. Settings → Pages → Build and deployment：选择 **Deploy from a branch**，Branch=main、Folder=/(root)，Save。生效后网页入口预计为 https://Cacacarlos1221.github.io/global-market-radar/ ，但在启用前可能返回 404。
2. Actions：确认 Workflow 已允许运行，仓库默认 Actions 策略未禁用。
3. Actions → Daily market data and HTML → Run workflow：可立即进行首次采集；观察日志内的成功/缺失行情。
4. 建议检查 Settings → Actions → General 的 Workflow permissions。工作流自带 `permissions: contents: write`，但组织策略仍可能阻止提交。
5. 每日 UTC 00:15（北京时间 08:15）尝试执行，GitHub 的定时任务可能延迟，不能保证 09:00 前交付。
6. ChatGPT 定时晨报与仓库自动采集**并非天然同一份数据**。维护任务应根据 data/daily 快照核验数据、填充 analysis JSON，并标注来源。

## 手动操作

```bash
python -m unittest discover -s tests -v
python -m scripts.pipeline                    # 今天采集+渲染；已存在快照会跳过采集
python -m scripts.pipeline --render-only      # 离线重渲染；改 analysis 后运行
python -m scripts.pipeline --date 2026-11-04  # 指定“报告日”，但仍抓当前数据，请勿用作历史回补
python -m scripts.stats --asset AUD_CNY --compare NASDAQ --days 60
```

**切勿**把指定过去日期的 `--date` 误当成历史行情回补：该参数只是报告日标识，数据永远是本次访问到的最新行情。过去日补录需要专门的 as-of 数据获取工具和证据。

## 失败与降级

- 价格 API 429 / 503：记录 status=unavailable 和 error；不填充虚构数据、不从其他时间段挪数据。
- 新闻 RSS 不可用：保留 source_errors、网页注明没有新闻。
- Git push 失败：检查 Actions 日志、保护分支、权限、是否发生并行冲突。
- 时区或交易日：核查 report_date、market_date、observed_at_utc 三列，先确认美股前一交易日是否休市。
- 分析任务缺失：HTML 展示“待补充”，不会自动拼凑市场原因。
- 已生成当日 snapshot：默认拒绝覆盖；缺失数据的修复需要后续版本化重采集（见 ARCHITECTURE.md），不可偷偷改写历史。

## 自动分析写入

将当日分析 JSON 写入 `data/analysis/YYYY/MM/YYYY-MM-DD.json`，文件日期必须等于内部 report_date。推送此文件后，GitHub Actions push 监听器自动 `--render-only` 重建 HTML。直接修改 HTML 可能在下次运行中被覆盖，应优先编辑分析 JSON。

## 数据风险

- 本仓库默认公开，严禁写入交易账户、API 密钥、内部业务资料。
- 免费公开接口可能有非商业用途或速率限制；确认服务条款再扩大调用量。
- 重要财经新闻应核验原始报道；自动 RSS 只是检索线索。
- 后续新增 backtesting 时需要冻结“盘前预测时间戳”，防止用盘后数据修正预测。

## 2026-11 新版06引用与04新闻综述

- 维护任务应在 `data/analysis/YYYY/MM/YYYY-MM-DD.json` 写入 `news_digest` 和 `news_sources`，每条摘要均附可追溯 source_ids。
- 不要将 RSS 标题自动总结成已核实事实；先阅读可信来源，确实核实后再给出事件摘要、市场影响和证据链接。若无法核实，保持04待补充。
- 新闻原始素材仍在 data/daily 和 data/history/events.csv 中，网页06默认收起原始 RSS 新闻列表；只要报告需要引用，可在 news_sources 中单独添加。
- 原06数据质量已移到页脚简要状态，错误仍按数据快照保留。历史分析缺少 news_digest 不会失败，只显示缺失提示。
- 只要更新 analysis JSON，现有 GitHub Actions 会 `--render-only` 更新 HTML；新格式的无效 source_ids 会使构建报错，需修正而不是删除引用。

## 缺失指标单独补采（2026-11）

- 日期已有原始快照时，普通日报采集不再修改它，新增指标会显示缺失。
- 仅针对当天运行 `python -m scripts.backfill_quote --asset USD_CNY`，GitHub Actions 可用 Backfill one missing quote 手动触发。脚本只访问 USD/CNY，不重新采集新闻或美股。
- 保存独立补采文件到 data/supplements/YYYY/MM/YYYY-MM-DD/USD_CNY.json，包含上游行情观测时间、实际采集时间、对照原始快照时间和来源。
- 渲染 HTML 时叠加补采记录，卡片标明补采 UTC 时间，并写入历史 quotes.csv。原始 data/daily JSON 保持不变。
- 补采时间晚于早晨正式快照，不能冒充 08:15 的盘前价格；无法抓到可靠报价时应失败，而不是估算或造数。

## 同一市场行情源滞后与官方修正

对同一个市场的主要指数，比较 market_date；发现单项滞后时先查官方交易所或可靠原始来源。无法核验时标注“疑似滞后”，不补造数据。

已核验的旧快照数据可以使用 data/supplements/<year>/<month>/<report-date>/<asset-key>.json 的 source_correction 修正，需满足原记录已存在、修正后的 market_date 更晚且不超过 report_date、HTTPS source_url 与 quote.source_url 一致。修正只叠加在生成 HTML 的视图上，原始快照不动；必须记录真实采集时刻与来源。不要在补录时虚构原始观察时间戳。历史行情CSV当前仍保存原始采集结果，研究时须合并独立修正记录。

## 单次完成的 ChatGPT 总控任务（2026-11）

- 每天北京时间08:15由 ChatGPT “全球市场雷达仓库维护”执行主总控；GitHub 定时采集在08:05、08:15、08:35、09:05提供独立兜底，08:50另有 ChatGPT “GMR 晨报补救验收”进行二次修复。
- 先读取当日 `data/daily/` 和最近 GitHub Actions：若当天无快照且无正在运行的采集任务，就创建 `data/requests/YYYY/MM/YYYY-MM-DD.json`，以 GitHub push 启动采集；若已在运行，优先检查日志。任务重试须有上限，避免无休止地重复 push。
- GitHub 的采集阶段只写原始数据，不再发布缺少AI分析的当日 HTML。必须得到 `data/analysis/` 中符合数据字典的完整分析 JSON，push 才会进行 `--render-only`。
- `python -m scripts.release_check --date YYYY-MM-DD` 用于校验本地发布产物包含01–06全章节、当日分析、核心行情与新闻引用；这个脚本不检测线上 GitHub Pages。
- ChatGPT 总控任务应再检查 GitHub Actions 成功提交、Pages deployment 成功，并尽可能验证公开页面日期和摘要与仓库内容一致。所有这些环节完成才汇报 `COMPLETE`；否则给 `DEGRADED` 或 `FAILED` 和对应链接。
- 自动任务不能保证无限期等待。执行期间可依次重试、有界恢复；遇到 GitHub权限限制、源数据不可用或超过执行窗口时必须明确汇报失败，保留当次诊断记录，不得说“已完成”。
- 如未来自部署 V2 Agent Harness，可以承接上述同一契约，将AI分析和重试放进持久化 worker，做到真正可恢复的工作流。

## 15:30 盘后复盘工作流

盘后复盘独立于实验 Agent。北京时间09:30前，晨报 Github workflow 在分析存在时运行 freeze-only，冻结预测方向、组合研判、板块映射、预选代表股到 data/forecasts；09:30后不可补冻或假装历史预测。下午工作日15:30/15:50，close.yml 执行采集和兜底，同样使用 market-radar-writer 并发组。

日常命令：

    python -m scripts.close_review --freeze-only
    python -m scripts.close_review --collect-only
    python -m scripts.close_review --render-only
    python -m scripts.close_review --check --date YYYY-MM-DD

代码中的 --date 绝非历史行情回填开关；collect-only/freeze-only 同时验证当前北京时间和日期。单日真实数据写入 data/close，分析数据写入 data/close_analysis；推送后自动渲染 reports/close。若自动采集失败，可推送 data/close_requests/YYYY/MM/YYYY-MM-DD.json 请求当天再采集。源站异常、无当日沪深300收盘K线时不冒充已结算，也不擅自宣布休市；保留原始错误。

盘后 GPT 总控需要检查晨报冻结、事实快照、新闻原始发布时间、来源引用、发布校验、GitHub Actions 及 Pages 实际上线状态；仅全部成功才报告 COMPLETE，否则明确 DEGRADED/FAILED。自动化无法无限期阻塞等待，运行时可作有限重试，最终必须反馈真实状态。

## 盘前冻结缺失的恢复规则

盘后任务**不得因为缺少 data/forecasts 而停止或只报 FAILED**。正常采集观察数据及 GPT 分析；有晨报时对照晨报板块（不算命中率），晨报缺失时采用固定观察池。若基准沪深300暂时缺数据，也继续抓取其他同日板块与股票并诚实标注不可计算超额收益。只有没有任何可靠同日行情时才不能形成有效收盘行情快照。报告质量/发布失败与预测准确率不可评分是两个不同状态。


## 2026-11-05 起：晨报自动化四道保障与完整验收

**每日北京时间执行顺序（不需要用户消息触发）**：

- 08:05：GitHub Actions daily.yml 主动拉取快照，提前避开08:15总控/采集同一时刻起跑的问题。
- 08:15：ChatGPT「全球市场雷达仓库维护」总控检查今日快照、主动补触发、核验新闻并向 data/analysis 写入完整分析；GitHub Actions 在 08:15 再次进行幂等兜底。
- 08:30：ChatGPT「每日全球市场与A股晨报」单独推送聊天消息；它不是仓库发布的成功凭据，尽可能与 data/daily 同口径。
- 08:35：GitHub Actions 第三次幂等补采或重渲染。分析文件推送会自动触发同一 workflow。
- 08:50：ChatGPT「GMR 晨报补救验收」独立检查日快照、分析、HTML、Pages 与 forecast，不依赖08:15主控会保持运行；缺失时有限次数主动补采、研究分析及重新触发 GitHub 渲染。
- 09:05：GitHub Actions 最后一次盘前冻结/HTML 兜底。分析若在09:30前就绪，则 daily.yml 先运行 freeze-only，再验证完整HTML；超过开盘不能伪装为盘前冻结。

**新增可重复的机器验收**：
    
    python -m scripts.morning_audit --date YYYY-MM-DD --require-published

该命令不访问外网，只对 GitHub checkout 的 data/daily、data/analysis、reports/index 和 data/forecasts 做本地交叉检查；报告层状态和冻结评分能力单独输出，news_digest、六章、六核心指标通过 release_check 联合验证。注意它不验证 Pages HTTPS/部署版本，必须由ChatGPT总控继续核对。出现 PENDING/FAILED/DEGRADED 或数据新鲜度问题需如实记录并尽最大能力恢复，不能把脚本退出码0就当作线上完整发布。

**边界**：四次 GitHub cron 并不代表 GitHub 承诺按分钟触发，ChatGPT任务也不会在任务返回之后无限轮询。08:50 是独立补救任务，能够避免仅靠用户提醒，但外部行情中断、GitHub限流或插件授权异常依然可能导致失败，届时必须反馈错误和当前状态。


## 核心指标的自动单项补采（2026-11-05）

原始日快照是不可变记录，早上08:05采集失败的个别核心报价**不会被直接重新写入 data/daily**。daily.yml 的08:05、08:15、08:35及09:05幂等触发现在都会在存在原始快照后运行：

    python -m scripts.backfill_missing --date YYYY-MM-DD

该脚本仅检查 USD_CNY、AUD_CNY、NASDAQ、SP500、DOW、AUD_USD 六大核心资产中原始 status=unavailable 或缺失的记录；如对应 data/supplements/YYYY/MM/YYYY-MM-DD/<asset>.json 已存在则跳过。重试成功的价格写入独立补采文件，记录真实补采时间，原始快照与缺失错误保留；未成功则记入日志，**不能补零、虚构行情或悄悄覆盖原始JSON**。

渲染层用 pipeline.with_supplements 叠加有效补采，scripts.morning_audit 也按同样视图验收，避免错误地把已补好的指标判为缺失。补采源可能滞后，仍需核实实际 market_date 与 observed_at_utc，不能将稍晚取得的报价冒充08:05原始采集价。

`scripts.backfill_quote` 的手动补采模式已增加正式分析门禁：即使补到报价，**没有具备market_summary、a_share_outlook、非空news_digest.items及有效来源引用的完整分析JSON时，也不会单独渲染HTML**。自动批量补采强制使用 render=False，由daily.yml在完整分析准备好后统一渲染并执行release_check/morning_audit。短暂来源异常不会导致一次早采失败永久固化到页面，但任何上游持续异常仍须按DEGRADED/FAILED报告。

## 国内指数上游行情滞后排查（2026-11-05）

- 已确认 Yahoo Finance 的 `000001.SS` 在11月5日08:18仍返回11月3日上证综指3608.10，尽管同一快照沪深300已更新11月4日。这是**源数据过期而不是GitHub触发失败**。11月4日真实上证收盘3686.17（+2.16%），详见[data/supplements/2026/11/2026-11-05/SSE.json](../data/supplements/2026/11/2026-11-05/SSE.json)。
- `scripts/sources.py` 对上证及沪深300尝试东方财富日K线接口作为优先行情源（`1.000001` / `1.000300`），只取中国市场已结束的交易日，不使用当天未收盘日K线；失败自动回退 Yahoo。该公开接口**并非交易所官方 API**，可能被限流和返回缺失，需运行日志/快照验证。
- 同一市场两项指数若市场日期不一致，会在采集数据中把较旧一项标记为 `stale` 而非 `ok`，附带异常原因。原始快照永不重写；有可核验的历史修正另存补录文件。11月5日上证修正来源为同花顺收盘快讯（并由英为财情历史行情交叉核对），**不是交易所官方直连**。
- CI 测试覆盖东方财富数据解析、未完结日线剔除、代码校验和 Yahoo 异常回退。明天必须验收实时接口成功返回（CI不能验证远端接口未来可用性）。

## 订正层研究数据验收

运行 `python -m scripts.curate_data` 可重建每日报价及全历史订正 CSV，且重复运行输出字节稳定；源修正变化通过 SHA256 与 Git 历史留痕。每天的 `daily.yml` 在单资产补采之后执行，原始文件不重写。检查 `data/curated/manifest.json` 的 `daily_files`、`quote_rows`、`source_corrected_rows`、`return_usable_rows`，不要仅以行数判断数据可信。模型训练优先筛选 quality_flags、`usable_for_return_analysis` 及 `available_at_utc`，避免盘中价当日终价。


## 盘后行情采集缓慢、API 502 与并发排队恢复（2026-11-05）

- 在Github Actions查看 `A-share after-close verification` 的具体run，而不能仅看绿色success：北京时间15:30前触发会返回 `not_collection_window`，不代表当日已采集。当前workflow将PRE_CLOSE_SKIPPED写入Actions step summary。
- 盘后workflow使用独立 `market-radar-close-writer` 并发组，避免早晨 `market-radar-writer` 或长采集导致修复任务连续排队被取消。任务内部对东财公开API逐次限时，并打印GMR_CLOSE阶段日志与最终可核验报价数量。
- 若当天原始 `data/close` 已落库但板块列表有HTTP 502，不覆盖原始快照；自动调用 `python -m scripts.close_review --enrich-only --date YYYY-MM-DD`，从以前保存的板块身份映射重新请求当天日K并保存 `data/close_revisions`。检验recovered_board_names，避免把未恢复的板块认为可评分。
- `close.yml` 运行 `--render-only` 和 `--check`，预期输出 `published=true`，同时如实显示COMPLETE/DEGRADED；后者往往是榜单接口、个股K线或来源缺口，而不是HTML未发布。
- 发布后同步检查`data/close_analysis` 的GMR summary与数据修订视图一致，特别是命中率、相对沪深300收益以及不应计分的代理主题。
- 16:25的“GMR盘后补救验收”是第二道独立救援任务，不能替代15:30工作流自身的质量门禁，不能无限等待第三方API恢复。查看CI和GitHub Pages真实发布版本后再对外宣称COMPLETE。


## 板块列表 HTTP 502 多域名降级（2026-11-05 追加）

- `scripts.close_review.json_api` 对行业和概念板块 `clist/get` 采用 `push2.eastmoney.com` → `push2delay.eastmoney.com` → 对应分流站点 `17.push2.eastmoney.com`（行业）或 `79.push2.eastmoney.com`（概念）的有界故障切换，并设置公开查询参数 `ut`。各请求遵循短超时和限速，失败日志记录每个尝试过的域名。
- 排行只采行业、概念各前三页、每页40个候选，供当日盘后Top5筛选；**不宣称覆盖供应商全部板块**。热门主题必须再由当日日K核对，不能仅凭实时榜单涨幅与昨天数据推出日收盘。
- 晨间已固定的关注主题**不依赖是否进入当日涨幅前120的排行**：从早于当天的已核验板块映射中补齐身份，再向K线端点请求本交易日收盘。旧数据仅作板块名称与代码映射，不参与当日涨跌计算。
- 若三个列表域名都不可用，保留板块榜单缺失说明并继续出具可核验的沪深300、预选股与固定板块观察报告；绝不凭历史榜单或少数股票制造当日Top5排名。已经封存的原始和修订数据不原地修改。
- CI包含：HTTP 502时切换备用站点、追加公共token、排行榜只有部分主题时仍可补齐既有关注池、以及原始快照不可覆盖等回归测试。


## 2026-11-09 盘后缺报告复盘及调度改造

**事故事实（北京时间）**：11月9日A股正常交易，盘前预测08:14:16完成冻结；ChatGPT旧盘后总控原计划15:30，实际15:38:50才启动，并在15:39:38返回，早于15:40左右正式收盘JSON落库。该轮只触发了GitHub采集请求，未写入`data/close_analysis/2026/11/2026-11-09.json`；16:39审计时，原定16:05的独立补救任务最新运行记录仍停在11月8日。缺失后续研究JSON导致HTML与盘后首页停留在上一交易日。GitHub 15:30/15:50两个`close.yml` cron截至审计时没有同日schedule运行记录；GitHub内部跳过/延迟原因无法从不存在的运行日志判定，**不能谎称是行情API报错**。同日15:39的push运行正常，15:40已将有效当日行情落库。

**当天补救**：基于不可变当日收盘JSON、有效08:14冻结与独立核实的11月9日收盘报道、国家统计局10月CPI/PPI，新增完整盘后分析JSON；分析push触发close.yml渲染，生成当日HTML、更新盘后首页，Pages部署成功，原始收盘快照不变。九条晨间主题为mixed/watch，明确方向预测覆盖0/9，不能把0个可评分样本算成预测准确率。

**以后接力时间（北京时间，2026-11-10起）**：

1. **15:30 / 15:50 / 16:12 GitHub `close.yml`**：三道相互独立的收盘行情采集机会。每次严格检验交易日、当地时间和同日K线；当日文件已存在直接复用，不创建重复行情快照。GitHub cron可能被延迟甚至未触发；并不能提供准点保证。
2. **15:55 ChatGPT盘后总控**：安排在典型采集完成之后，必须优先读取已落库行情，直接进行GMR独立研究、新闻核实、提交结构化分析、触发HTML与验收；不得在GitHub运行中就结束并宣称完成。
3. **16:25 ChatGPT独立补救验收**：和总控错开30分钟，再检查`data/close`、`data/close_analysis`、HTML、Pages及有效新闻归因；若缺分析立即补做而不是等待或仅发失败告警。若已经完整则不要覆盖。它还负责把指数映射缺口推送给用户。

**注意**：GitHub Actions自身只能负责确定性采集、渲染及测试，不能替代需要经过可靠外部资料核验的GPT盘后研究。如果ChatGPT调度平台实际没有唤醒救援任务，现有GitHub cron无法凭空生成研究JSON。本机制减少任务赶在数据之前结束的风险，但仍需要持续审计两套调度记录，不能承诺绝对准点交付。


## 2026-11-10 盘后自动事实版防断链与上午预检

**根因与限制**：2026-11-09 的收盘采集由用户/ChatGPT提交请求后完成，但ChatGPT主任务在事实数据落库前结束，补救任务未在用户检查时留下当日记录；另外GitHub的定时事件存在跨日严重延迟，部分11月9日应运行的收盘cron直到11月10日凌晨才产生 `schedule` 记录。GitHub schedule 并无准点保证，不能依赖单一GitHub cron/ChatGPT调度做“必定15:30发布”的承诺。晨盘之所以稳定，是因为分析+行情早晨协同及时推送，而盘后旧链路只负责自动采集、不负责研究出稿。

**新增防断链设计**（见 `scripts/close_facts_fallback.py`、`scripts/close_review.py`、`scripts/close_render.py`、`.github/workflows/close.yml`）：

1. `close.yml`在15:30之后取得真实本地交易日收盘行情、`--enrich-only`完成后，如果尚无`data/close_analysis/YYYY/MM/YYYY-MM-DD.json`，自动生成`data/close_fact_analysis/YYYY/MM/YYYY-MM-DD.json`。代码只取已核实的日K、预先冻结板块、同日代表股与盘后事实热板块，**不读取RSS标题充当已核验新闻、不猜因果，也不事后改变盘前方向**。
2. `render_close`优先选择`data/close_analysis`（独立GMR研究）；只有它不存在时才使用`data/close_fact_analysis`。两种文件在不同目录，避免ChatGPT人工研究与机器人同时提交同一JSON的Git冲突；原始`data/close`和已有正式研究都不得覆盖。
3. 如仅事实版存在，HTML醒目提示**「自动收盘事实版（DEGRADED），待独立新闻研究」**；`--check`返回`published=true, status=DEGRADED, analysis_mode=facts_only_fallback, has_independent_research=false`。即使GitHub绿色成功，这不是GMR完整盘后研究完成，更不应报告COMPLETE。没有任何有效同日行情时**不生成**事实版，不能用旧数据代替。
4. ChatGPT 15:55主总控和16:25独立后援已经同步明确：当天如果只有事实版和HTML，**仍必须继续独立核验可靠新闻、写入完整`data/close_analysis`**，通过研究文件push触发`close.yml`渲染升级。两条任务均不得仅因为事实版存在就提前收工，或覆盖已发布的真实研究。
5. `scripts/close_preflight.py` + `.github/workflows/close_preflight.yml`每个交易日北京时间09:20预检，核对当天09:30前冻结、选取最近的**真实历史收盘快照**复制到临时目录做隔离测试：移除研究→生成事实版→验证DEGRADED页面→恢复历史研究→验证研究版优先。此演练只在临时目录操作，绝不修改历史行情/预测/报告。GitHub预检cron也可能严重延迟，不能被当作可靠提醒手段。

**命令与手工验收**：
```bash
python -m scripts.close_preflight --date YYYY-MM-DD
python -m unittest tests.test_close_facts_fallback -v
python -m scripts.close_facts_fallback --date YYYY-MM-DD
python -m scripts.close_review --render-only
python -m scripts.close_review --check --date YYYY-MM-DD
```

第一次运行事实版脚本仅在当天已存在有效收盘快照且独立GMR研究缺失时创建审计文件；重复运行幂等。`--check`必须同时看`analysis_mode`和`has_independent_research`，不能只看`published`。2026-11-10上午真实历史快照隔离预检的GitHub run： https://github.com/Cacacarlos1221/global-market-radar/actions/runs/42732642043 。

**风险边界**：这层修复能消除**「收盘行情已被GitHub成功采集，但缺研究就连当天页面都没有」**的故障；它不能保证GitHub或ChatGPT定时器绝不延迟，更不能让确定性脚本代替独立可信的新闻研究。实际完整报告仍以正式`data/close_analysis`和Pages验收为准。


## 2026-12-09 晨报可靠性加固

- 直接故障证据：12月9日主总控于北京时间08:22:41启动，08:22:55提交采集请求，08:23:11结束，而快照08:23:14才落库；补救任务08:48:40提交分析。不是25分钟模型推理，也不能据此断言GitHub全站故障。
- daily.yml 只允许main生产写入，执行时检出最新main，原始快照、有效行情、冻结及HTML分阶段提交。中途失败保留已经提交的成果；不得force push或覆盖已有快照和冻结文件。
- morning_watchdog.yml 独立于GPT执行，北京时间08:12、08:37、09:05、09:35检查；前两轮可在没有活跃daily run时各发一次恢复dispatch。已有快照不会重复采集。缺研究时发出明确WAITING_RESEARCH，不生成假分析或占位首页。
- scripts.morning_delivery 状态：WAITING_FACTS / WAITING_RESEARCH / WAITING_RELEASE / INVALID_INPUT / REPOSITORY_READY。每轮Actions artifact保留30天，记录事实、订正、分析、冻结文件SHA256、独立发布与冻结检查。daily内的状态是本地工作区检查；watchdog检出main并核验线上首页、日期页HTTP内容SHA256。线上无法确认则为DEGRADED，不以GitHub绿色运行代替上线验收。09:00后仍缺完整仓库报告则工作流明确失败；09:30后缺冻结单列告警，交易日仍需核实。
- 研究仍由ChatGPT主总控及独立补救任务提供；目前没有另行配置具备可靠检索能力的API worker，因此不能保证在两个研究任务同时失败时自动生成经核验的新闻。不得用无源摘要或模板绕过质量门禁。若未来启用独立API worker，应单独设置凭证、预算和来源核验，接入同一只新增、不覆盖的分析提交契约。
- 手工验收：`python -m unittest discover -s tests -v`；`python -m scripts.morning_delivery --date YYYY-MM-DD --output /tmp/gmr-status.json --check-pages`；Actions中可下载morning-delivery或morning-state审计JSON。回滚使用Git revert代码提交，不回退或改写已产生的行情、分析、预测记录。

## 2026-12-18 生产恢复补充

- 盘后行情源异常时，先看 `data/close_diagnostics/YYYY/MM/YYYY-MM-DD.json` 和对应 Actions artifact；只有 `data/close` 存在且内部 `market_date` 等于报告日才算取得收盘行情。诊断文件不等于行情快照或可发布报告。
- 盘后采集已增加 K 线多域名切换、个股同日 Yahoo 备用源、板块连续失败熔断，以及采集/修订/事实版/HTML 分阶段提交。原始收盘快照仍不可覆盖；后续补数只能写入带 SHA256 的修订层。
- 延迟到次日的 schedule 会优先从 push 数据路径或最近待处理请求/冻结文件确定目标日期；跨日补采仅在工作流显式启用且存在同日锚点、日期不超过 4 天时开放。不得用 `--date` 单独回补历史价格。
- 晨报 GitHub schedule 即使超过 09:30 也会保存带真实采集时间的原始事实，但不会补冻。迟到事实不能被伪装为盘前快照，报告质量标记 DEGRADED；watchdog 可在北京时间 16:30 前对缺失事实做一次有界补触发。
- `close_preflight` 的预测冻结检查与历史事实版回归测试分离；无冻结时显示 DEGRADED，但继续执行回归测试，避免评分门禁阻断盘后安全网。
