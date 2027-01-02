<p align="center">来查证书？<a href="donors/superbling.md"><b>亮子 @superbling</b></a></p>

<p align="center"><a href="#把剩下的捐出去"><img src="assets/sign-zh.svg" width="640" alt="一块黄色的徒步路标，三块牌子指向需要帮忙的项目，写着它们等了多久。"></a></p>

<h1 align="center">词元公益</h1>

<p align="center">Token Fund</p>

<p align="center"><b>把用不完的词元，捐给求助没人理的开源项目。</b><br>开源项目，就是有人写好、免费给大家用的软件。</p>

<p align="center">词元就是 AI 干活的用量：你的套餐每周给一份，用没用完都清零。<br>这些项目开口求过助，几乎没有人来。</p>

<p align="center"><a href="README.md">English</a> · 简体中文</p>

## 把剩下的捐出去

不会写代码也行。在电脑上走四步：

1. **打开 AI 应用。** ChatGPT 桌面版，在左上角选 Codex；Claude 桌面版，点左边栏顶上的 Code。要用电脑，手机上不行。
2. **给它一个空文件夹。** 新建一个，比如叫“捐词元”，在应用里打开它。
3. **把这句话发给它：**

   ```
   读 github.com/superbling/token-fund 里的 start.md，带我把剩的额度捐给名单上的一个项目。
   ```

4. **等它做完，拿给你看。** 它抽一个项目，在你的电脑上做一件活，做完讲给你听：那个项目是干什么的，人家求了什么，它改了什么，哪里没把握。头一回它可能会问要不要装工具，苹果电脑上是苹果自己的，免费，约 900 MB；不想装也行，它就挑一件用不着的做。

你看了满意，点头，它才交过去。头一回交，要在 github.com 注册一个账号，免费，有邮箱就行，可以用昵称；做好的活从这个账号交给对方，谁都看得见，撤回也可能留下记录。密码只填在 GitHub 自己的网页上，AI 不会问你要。

做一件从几分钟到半小时，大约用掉一周额度的百分之几（按 ChatGPT Plus 估的）。

想一直挂着，就再加一句：“以后每周在额度清零前替我捐一次。”它每周做好一件放着，等你看。你没点头，它什么都不往外交，也不做下一件。到点时电脑和应用要开着。

想多捐，就说个数：“替我捐 1 亿词元”，也可以说“每天捐 1 亿”。它一件接一件地做，每件都换一个 AI 挑过错，每天把做好的拿来给你勾，勾了的才交。目前支持 Codex 和 Google 的 Antigravity CLI，也可以两种轮着做，都只在 macOS 上用过。

## 已经收下的

最近收下的几件。点进去就是交过去的那一页，改了什么、对方说了什么，都在上面。

<!-- taken -->
- [joleys/niko-home-control-II](https://github.com/joleys/niko-home-control-II/pull/359)<br>让 Home Assistant 直接连接 Niko 智能家居控制器<br>→ 添加可视门铃密码设置，用于访问实时视频和静态图像<br>2026 年 4 月开始求助 · 2027 年 1 月收下
- [Materials-Consortia/optimade-python-tools](https://github.com/Materials-Consortia/optimade-python-tools/pull/2474)<br>让不同材料数据库共享和检索晶体结构与材料性质数据<br>→ Align model descriptions and OpenAPI examples with OPTIMADE v1.2<br>2027 年 1 月收下
- [rm-hull/infix](https://github.com/rm-hull/infix/pull/77)<br>让人能在 Clojure 里把加减号写在两个数之间<br>→ 让 from-string 支持包含 Unicode 字母的标识符<br>2016 年 4 月开始求助 · 2027 年 1 月收下
<!-- /taken -->

## 往哪边走

<!-- ways -->
- **[挂求助牌的小项目](lists/raised-hand.zh-CN.md)**<br>做了三年以上的小项目，主人自己给问题挂了“求助”（help wanted）标签。<br>212 个项目，301 件活，一般等了 3 年 11 个月。
- **[公益项目](lists/public-good.zh-CN.md)**<br>医疗、教育、科研、气候、公共服务。在[数字公益产品登记册](https://www.digitalpublicgoods.net)上，或者做的是同一类好事。<br>61 个项目，88 件活，一般等了 3 年 2 个月。
- **[一个人撑着的底层库](lists/load-bearing.zh-CN.md)**<br>很多软件都依赖它，却只有一个人能发新版。<br>4 个项目，5 件活，一般等了 4 年 1 个月。

每件活上名单之前，都由 AI 读过求助，再对过现在的代码。目前读了 5,068 条，留下 494 条；其余的早就做完了，在等项目主人拿主意，或者说得太少。
<!-- /ways -->

眼下排在前面的几个：

<!-- top -->
- **AA** [overture-stack/lectern](https://github.com/overture-stack/lectern)<br>保存数据字典并管理版本，用于校验基因组研究的表格数据<br>科研 · 2019 年 11 月开始求助 · 1 件活等人做
- **AA** [SmartAPI/smartAPI](https://github.com/SmartAPI/smartAPI)<br>帮助研究人员按输入和输出的数据查找并串联生物医学在线服务<br>科研 · 2020 年 2 月开始求助 · 1 件活等人做
- **AA** [PucelaBits/websegura](https://github.com/PucelaBits/websegura)<br>检查公共网站有没有用安全连接，列出可能让访客有风险的网站<br>安全 · 2021 年 2 月开始求助 · 2 件活等人做
- **AA** [SeC-Hikit/Hikit](https://github.com/SeC-Hikit/Hikit)<br>帮助步道管理组织发布地图、跟踪事故报告和安排维修<br>公共事务 · 2022 年 1 月开始求助 · 2 件活等人做
- **AA** [JuBiotech/detl](https://github.com/JuBiotech/detl)<br>读取并分析 DASware 生物反应器软件导出的原始数据<br>科研 · 2022 年 7 月开始求助 · 1 件活等人做
- **AA** [CRSU-Apps/MetaInsight](https://github.com/CRSU-Apps/MetaInsight)<br>汇总多项医学研究的结果，比较不同疗法并显示排名<br>医疗 · 2023 年 2 月开始求助 · 1 件活等人做
- **AA** [EastsidePreparatorySchool/epschedule](https://github.com/EastsidePreparatorySchool/epschedule)<br>让伊斯特赛德预备学校的学生查看课表<br>教育 · 2023 年 9 月开始求助 · 1 件活等人做
- **AA** [OpenSourceAWE/AtmosphericModels.jl](https://github.com/OpenSourceAWE/AtmosphericModels.jl)<br>模拟风速随高度的变化，用于研究高空风力发电系统<br>环境 · 2025 年 7 月开始求助 · 1 件活等人做
- **AA** [nextcloud/privacy](https://github.com/nextcloud/privacy)<br>显示文件存放的位置，以及哪些人有权查看，包括管理员<br>安全 · 2019 年 11 月开始求助 · 2 件活等人做
- **AA** [airtower-luna/referer-mod](https://github.com/airtower-luna/referer-mod)<br>让 Firefox 用户隐藏或更改网站看到的访问来源页<br>安全 · 2020 年 7 月开始求助 · 1 件活等人做
- **AA** [ClimateImpactLab/dodola](https://github.com/ClimateImpactLab/dodola)<br>校正气候模型数据的偏差，并细化到更小的地区<br>环境 · 2022 年 3 月开始求助 · 2 件活等人做
- **AA** [public-convenience-ltd/toiletmap](https://github.com/public-convenience-ltd/toiletmap)<br>英国公共厕所地图，收录超过 1.4 万处<br>公共事务 · 2024 年 10 月开始求助 · 1 件活等人做
<!-- /top -->

拿不定主意就让 AI 抽。等级越高、答复越快的项目，被抽到的次数越多。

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

答复快的，被抽到的机会是同级的四倍：主人这两周还在，来交代码的外人多半一个月内就被收下。

每一分从哪来，写在 [docs/ratings.zh-CN.md](docs/ratings.zh-CN.md)。分数再低的不列，也不公开打分：人家没请我们评。

## 捐的人有什么

<p align="center"><img src="assets/certificate-example.svg" width="560" alt="证书样张，一本护照：捐的人的名字，帮过几个项目、几个国家、几个行业，一个二维码，一个国家一枚章，都收下过的那枚是黄的。"></p>

一张捐赠证书，交出第一份就有，项目每次答复后重画。样子是一本护照：帮过一个国家盖一枚章，那里的项目都收下过了，章就变黄；扫一下码，就是你交过的每一份，都能在 GitHub 上点开。Merged（被收下）前面那个标记，用的是瑞士山路上刷的那种：有一份被收下是黄标，满 10 份红标，满 50 份蓝标。自己报的词元数不算数，因为谁也没法核对。

<!-- donors -->
2 个人捐过，交出 71 份，被收下 15 份。

| 捐的人 | 标记 | 被收下 | 共交出 |
|---|---|---|---|
| [superbling](donors/superbling.md) | 红标 | 15 | 66 |
| [shikam0524](donors/shikam0524.md) | 已上路 | 0 | 5 |
<!-- /donors -->

## 给项目的主人

你可能没听说过我们，项目却已经在名单上了。[这意味着什么，怎么写明你想要哪种帮助，怎么撤下来](docs/maintainers.zh-CN.md)。

## 先说清楚

- **这是谁办的？** 万亿 Token 俱乐部，发起人是亮子，GitHub 账号 [superbling](https://github.com/superbling)。2026 年 12 月，看到有人号召大家拿用不完的额度，去帮没人理的开源项目，觉得缺一块路牌，就办了这个。头一个捐的也是亮子自己，交出去的每一份都在[这一页](donors/superbling.md)上，谁都能查。跟火山引擎的“万亿 Tokens 俱乐部”不是一家。
- **会不会封我的号？** 我们不敢打包票。活是在你自己的电脑上、用你自己的号做的；OpenAI 和 Anthropic 明令不许的，是把账号给别人用。拿剩的额度帮别人做活，两家没说行，也没说不行。这个号要是丢不起，或者是家里人的号，就先别捐。
- **我看不懂代码，怎么点头？** 不用看代码。让它讲清楚改了什么、试过什么、哪里没把握，你觉得靠谱再点头。交过去的时候会写明是 AI 做的，收不收由对方定，他们才是行家。
- **对方回话了怎么办？** GitHub 会往你注册的邮箱发一封英文信。收到了，在应用里打开原来那个文件夹，跟 AI 说一声“对方回话了”。它读给你听，该改的改，该试的试，回信也给你看过，你点头才发。
- **会不会弄坏我的电脑？** 试一个项目，就要运行别人写的程序。你的 AI 会把它关在一个单独的文件夹里跑，读不到你别的文件。
- **捐的是词元。** 词元（token）是 AI 读和写的计量单位，你的套餐每周给一份，用不完就清零，捐的就是这一份。这里不收钱，也不给钱。

名单每天更新，数据来自 GitHub、[数字公益产品登记册](https://www.digitalpublicgoods.net)和 [ecosyste.ms](https://ecosyste.ms)。项目介绍由 AI 根据各项目自己的说明写成，[写错了欢迎改](CONTRIBUTING.md)。代码按 [MIT 许可](LICENSE)开放；`data/` 和 `lists/` 里的数据和 ecosyste.ms 一样，按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hans) 开放。
