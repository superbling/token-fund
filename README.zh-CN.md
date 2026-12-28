<p align="center"><a href="start.md"><img src="assets/sign-zh.svg" width="640" alt="一块黄色的徒步路标，三块牌子指向需要帮忙的项目，写着它们等了多久。"></a></p>

<h1 align="center">Token Fund</h1>

<p align="center">你的 AI 额度每周清零，用没用完都一样。<br>这些项目开口求过助，几乎没有人来。</p>

<p align="center">算力公益创投。投算力，不募钱，不发币。</p>

<p align="center"><a href="README.md">English</a> · 简体中文</p>

## 把剩下的捐出去

对 Claude Code、Codex，或者任何能用命令行的 AI 说：

```
读 github.com/superbling/token-fund 里的 start.md，把我剩的额度捐给名单上的一个项目。
```

你的 AI 会抽一个项目，在你自己的电脑上做一件活，做完先给你看。你点头，它才用你的 GitHub 账号交过去。

想一直挂着，就再加一句：“以后每周在额度清零前替我捐一次。”它每周做好一件放着，等你看。你没看过、没点头，它什么都不往外交，也不做下一件。到点时电脑和应用要开着。

想多捐，就说个数：“替我捐 1 亿 token。”它一件接一件地做，每件都换一个 AI 挑过错，每天把做好的拿来给你勾，勾了的才交。目前只支持 Codex。

电脑上要有 git、Python 3 和登录好的 [GitHub 命令行](https://cli.github.com)。这里不用注册，登录信息不离开你的电脑。

## 往哪边走

<!-- ways -->
- **[挂求助牌的小项目](lists/raised-hand.zh-CN.md)**<br>做了三年以上的小项目，主人自己给问题挂了“求助”（help wanted）标签。<br>126 个项目，173 件活，一般等了 4 年 1 个月。
- **[公益项目](lists/public-good.zh-CN.md)**<br>医疗、教育、科研、气候、公共服务。在[数字公益产品登记册](https://www.digitalpublicgoods.net)上，或者做的是同一类好事。<br>23 个项目，35 件活，一般等了 3 年 9 个月。
- **[一个人撑着的底层库](lists/load-bearing.zh-CN.md)**<br>很多软件都依赖它，却只有一个人能发新版。<br>6 个项目，10 件活，一般等了 5 年 4 个月。

每件活上名单之前，都由 AI 读过求助，再对过现在的代码。目前读了 2,178 条，留下 217 条；其余的早就做完了，在等项目主人拿主意，或者说得太少。
<!-- /ways -->

眼下排在前面的几个：

<!-- top -->
- **AAA** [qiime2/q2-longitudinal](https://github.com/qiime2/q2-longitudinal)<br>微生物组分析软件的插件，用于比较配对样本和随时间的变化<br>→ [让配对距离分析的分组列变为可选，不填时把所有样本画在一起、不做统计](https://github.com/qiime2/q2-longitudinal/issues/114)<br>→ [在方差分析结果里展示整体模型的统计量，至少包括 F 值和 p 值](https://github.com/qiime2/q2-longitudinal/issues/151)<br>科研 · 2018 年 8 月开始求助
- **AAA** [public-convenience-ltd/toiletmap](https://github.com/public-convenience-ltd/toiletmap)<br>英国公共厕所地图，收录超过 1.4 万处<br>→ [给网站每个页面加上 meta description 标签](https://github.com/public-convenience-ltd/toiletmap/issues/1736)<br>公共事务 · 2024 年 10 月开始求助
- **AA** [overture-stack/lectern](https://github.com/overture-stack/lectern)<br>保存数据字典并管理版本，用于校验基因组研究的表格数据<br>→ [更新 schema 时若没有任何变化，就返回明确的错误，不再升版本号](https://github.com/overture-stack/lectern/issues/59)<br>科研 · 2019 年 11 月开始求助
- **AA** [numbas/numbas-extension-eukleides](https://github.com/numbas/numbas-extension-eukleides)<br>在在线数学测评题目中绘制可交互的几何图<br>→ [让获得焦点的可拖动点能用方向键移动，并用修饰键调节移动速度](https://github.com/numbas/numbas-extension-eukleides/issues/2)<br>教育 · 2020 年 6 月开始求助
- **AA** [glesica/mtdata](https://github.com/glesica/mtdata)<br>定期从多个来源收集公开数据并存入仓库的脚本<br>→ [让命令行能从指定的 Python 文件或已安装的包里加载存储类和数据集类](https://github.com/glesica/mtdata/issues/11)<br>→ [写文档说明数据按行保存的 JSON 格式，并附一个转成 CSV 的示例脚本](https://github.com/glesica/mtdata/issues/3)<br>公共事务 · 2021 年 9 月开始求助 · 还有 3 件
- **AA** [ClimateImpactLab/dodola](https://github.com/ClimateImpactLab/dodola)<br>校正气候模型数据的偏差，并细化到更小的地区<br>→ [把 core.py 校验函数里的 assert 换成专用校验异常](https://github.com/ClimateImpactLab/dodola/issues/190)<br>→ [补测试：validate 对每种不合格数据都会报错](https://github.com/ClimateImpactLab/dodola/issues/189)<br>环境 · 2022 年 3 月开始求助 · 还有 1 件
- **AA** [JuBiotech/detl](https://github.com/JuBiotech/detl)<br>读取并分析 DASware 生物反应器软件导出的原始数据<br>→ [为导出文件里的 Profiles、Requirements 和 Profile Columns 三节编写解析函数](https://github.com/JuBiotech/detl/issues/6)<br>科研 · 2022 年 7 月开始求助
- **AA** [City-Bureau/city-scrapers-det](https://github.com/City-Bureau/city-scrapers-det)<br>收集底特律政府机构公开会议信息的爬虫<br>→ [写一个 Scrapy 爬虫，抓取韦恩县机场管理局董事会的会议信息](https://github.com/City-Bureau/city-scrapers-det/issues/2)<br>公共事务 · 2019 年 11 月开始求助
- **AA** [MBKEngineers/collect](https://github.com/MBKEngineers/collect)<br>从多个政府网站抓取水文数据的 Python 脚本<br>→ [新增函数，读取 CNRFC 十天径流量预报表，可取单个站点或整张表](https://github.com/MBKEngineers/collect/issues/84)<br>→ [新增函数，抓取 CNRFC 预报点的实测流量序列并转成数据表](https://github.com/MBKEngineers/collect/issues/62)<br>环境 · 2022 年 4 月开始求助
- **AA** [toonarmycaptain/dionysus](https://github.com/toonarmycaptain/dionysus)<br>面向教师的命令行程序，用头像、昵称或姓名绘制学生成绩图<br>→ [改用 platformdirs 库，让应用数据在各操作系统上都存到规范的位置](https://github.com/toonarmycaptain/dionysus/issues/796)<br>教育 · 2025 年 8 月开始求助
- **AA** [HARBOR-Medical-AI/ChRIS\_ultron\_backEnd](https://github.com/HARBOR-Medical-AI/ChRIS_ultron_backEnd)<br>医疗计算平台的服务器端，管理用户、文件和处理流程<br>→ [让 pfcon 的 URL 字段接受不带点号的纯主机名地址](https://github.com/HARBOR-Medical-AI/ChRIS_ultron_backEnd/issues/505)<br>医疗 · 2023 年 4 月开始求助
- **AA** [openedx/frontend-app-learner-record](https://github.com/openedx/frontend-app-learner-record)<br>学习者查看项目进度和成绩、分享所获证书的网页<br>→ [把写死的 Completed 和 Partially Completed 两个标签改成可翻译的文案](https://github.com/openedx/frontend-app-learner-record/issues/457)<br>→ [创建记录链接失败时改用常驻的错误提示，并且不再弹出“链接已复制”](https://github.com/openedx/frontend-app-learner-record/issues/524)<br>教育 · 2024 年 12 月开始求助 · 还有 1 件
<!-- /top -->

拿不定主意就让 AI 抽。等级越高的项目，被抽到的次数越多。

## 项目的等级怎么来

两个问题，各十分，按低的那个定级。帮了忙却没人有空看，等于没帮。

- **值不值得帮**：一半的分看它对别人要不要紧，也就是有没有公益价值，是不是有很多软件靠着它；另一半看它开没开口求助，有没有人来过，主人还在不在做。
- **接不接得住**：手上已经排着几份没看，以前交过去的多久有回音，有没有自动检查。

| 等级 | 被抽到的机会 | 同时最多收几份 |
|---|---|---|
| AAA | B 的 8 倍 | 3 |
| AA | 4 倍 | 2 |
| A | 2 倍 | 1 |
| B | | 1 |

每一分从哪来，写在 [docs/ratings.zh-CN.md](docs/ratings.zh-CN.md)。分数再低的不列，也不公开打分：人家没请我们评。

## 捐的人有什么

<p align="center"><img src="assets/certificate-example.svg" width="620" alt="证书样张：一块黄色路牌，捐的人的名字，一排路标，被收下的填成黄色。"></p>

一张有编号的捐赠证书，交出第一份就有，项目每次答复后重画。标记用的是瑞士山路上刷的那种：有一份被收下是黄标，满 10 份红标，满 50 份蓝标。用了多少 token 照你自己报的写，但不算数，因为谁也没法核对。

<!-- donors -->
1 个人捐过，交出 2 份，被收下 0 份。

| 编号 | 捐的人 | 标记 | 被收下 | 共交出 |
|---|---|---|---|---|
| 0001 | [superbling](donors/superbling.md) | 已上路 | 0 | 2 |
<!-- /donors -->

## 给项目的主人

你可能没听说过我们，项目却已经在名单上了。[这意味着什么，怎么写明你想要哪种帮助，怎么撤下来](docs/maintainers.zh-CN.md)。

## 先说清楚

- **用的是你自己的套餐。** 账号从不共用，也不集中：OpenAI 和 Anthropic 都不许。把剩余额度捐给开源算不算“个人使用”，两家都没有说过，请自己看条款再决定。
- **东西是以你的名义交出去的。** 交之前自己看一遍，你的 AI 会等你。
- **跑的是陌生人的代码。** 编译、测试一个项目，就是在运行别人写的东西，别关掉你的 AI 自带的隔离。
- **没有发币。** 这里的 token 是你的 AI 干活用的那种。没有能换东西的积分，不收钱，也不给钱。谁拿这个名字卖币给你，都与我们无关。

名单每天更新，数据来自 GitHub、[数字公益产品登记册](https://www.digitalpublicgoods.net)和 [ecosyste.ms](https://ecosyste.ms)。项目介绍由 AI 根据各项目自己的说明写成，[写错了欢迎改](CONTRIBUTING.md)。代码按 [MIT 许可](LICENSE)开放；`data/` 和 `lists/` 里的数据和 ecosyste.ms 一样，按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hans) 开放。
