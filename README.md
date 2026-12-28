<p align="center"><a href="start.md"><img src="assets/sign-en.svg" width="640" alt="A yellow hiking sign. Three boards point to projects that need help and say how long they have been waiting."></a></p>

<h1 align="center">Token Fund</h1>

<p align="center">Your AI plan resets every week, used up or not.<br>These projects asked for help, and hardly anyone came.</p>

<p align="center">We fund open source with spare AI tokens. No money, no coin.</p>

<p align="center">English · <a href="README.zh-CN.md">简体中文</a></p>

## Give what you have left

Tell Claude Code, Codex, or any agent that has a shell:

```
Read start.md in github.com/superbling/token-fund and give my leftover tokens to a project on the list.
```

Your agent draws a project, does one job on your own machine, and shows you the result. When you say yes, it goes out as a pull request from your GitHub account.

To leave it on, add: “and do this every week before my plan resets.” Each week it finishes one job and keeps it for you. Until you have read it and said yes, nothing goes out and no new job is started. The app has to be open and the computer awake at that hour.

To give more, name an amount: “give 100 million tokens.” Your agent starts a round that does one job after the other, with a second model to look for faults, and brings you what is ready once a day. You tick what may go out. So far this runs on Codex only.

Your computer needs git, Python 3 and the [GitHub CLI](https://cli.github.com), signed in. There is nothing to sign up for here, and your logins never leave your computer.

## Which way

<!-- ways -->
- **[Raised hands](lists/raised-hand.md)**<br>Small projects, kept for three years or more, whose owner put a “help wanted” label on an issue.<br>126 projects with 173 open jobs. The typical one has waited 4 yr 1 mo.
- **[Public goods](lists/public-good.md)**<br>Health, schools, science, climate, public services. On the [Digital Public Goods](https://www.digitalpublicgoods.net) registry, or doing the same kind of good.<br>23 projects with 35 open jobs. The typical one has waited 3 yr 9 mo.
- **[Load-bearing](lists/load-bearing.md)**<br>Packages a lot of software depends on, which one person alone can release.<br>6 projects with 10 open jobs. The typical one has waited 5 yr 4 mo.

An AI read every job before it went on the list, and held it against the code as it is now. Of 2,178 “help wanted” issues read so far, 217 passed; the others were finished long ago, wait for a decision, or say too little.
<!-- /ways -->

Some of the best placed right now:

<!-- top -->
- **AAA** [qiime2/q2-longitudinal](https://github.com/qiime2/q2-longitudinal)<br>Plugin for microbiome analysis software that compares paired samples and changes over time<br>→ [Make the group column optional in pairwise distances, plotting all samples together without statistics](https://github.com/qiime2/q2-longitudinal/issues/114)<br>→ [Show the overall model statistics, at least the F statistic and the p-value, in the ANOVA report](https://github.com/qiime2/q2-longitudinal/issues/151)<br>science · asked in Aug 2018
- **AAA** [public-convenience-ltd/toiletmap](https://github.com/public-convenience-ltd/toiletmap)<br>Online map of more than 14,000 public toilets in the United Kingdom<br>→ [Add a meta description tag to each page of the site](https://github.com/public-convenience-ltd/toiletmap/issues/1736)<br>civic · asked in Oct 2024
- **AA** [overture-stack/lectern](https://github.com/overture-stack/lectern)<br>Stores and versions data dictionaries that define and validate tabular data collected for genomics research<br>→ [Reject a schema update that changes nothing with a clear error instead of raising the version](https://github.com/overture-stack/lectern/issues/59)<br>science · asked in Nov 2019
- **AA** [numbas/numbas-extension-eukleides](https://github.com/numbas/numbas-extension-eukleides)<br>Draws interactive geometry diagrams inside maths questions for an online assessment system<br>→ [Let the arrow keys move a focused draggable point, with modifier keys to change the speed](https://github.com/numbas/numbas-extension-eukleides/issues/2)<br>education · asked in Jun 2020
- **AA** [glesica/mtdata](https://github.com/glesica/mtdata)<br>Script that regularly collects public data from many sources and stores it in a repository<br>→ [Let the command line load store and dataset classes from a given Python file or installed package](https://github.com/glesica/mtdata/issues/11)<br>→ [Document the line-based JSON format the data is saved in and write an example script that converts it to CSV](https://github.com/glesica/mtdata/issues/3)<br>civic · asked in Sep 2021 · 3 more
- **AA** [ClimateImpactLab/dodola](https://github.com/ClimateImpactLab/dodola)<br>Runs the steps that correct climate model data and bring it down to a finer local scale<br>→ [Replace the assert statements in the dodola/core.py validation checks with a dedicated error that still fires under python -O](https://github.com/ClimateImpactLab/dodola/issues/190)<br>→ [Add tests that services.validate raises on bad data for each condition it checks (NaNs, names, timesteps, ranges, negatives)](https://github.com/ClimateImpactLab/dodola/issues/189)<br>environment · asked in Mar 2022 · 1 more
- **AA** [JuBiotech/detl](https://github.com/JuBiotech/detl)<br>Reads and analyzes raw data exports from DASware bioreactor control software<br>→ [Write parsers for the Profiles, Requirements and Profile Columns sections of the export files](https://github.com/JuBiotech/detl/issues/6)<br>science · asked in Jul 2022
- **AA** [City-Bureau/city-scrapers-det](https://github.com/City-Bureau/city-scrapers-det)<br>Scrapers that collect public meeting information from Detroit government agencies<br>→ [Write a Scrapy spider that collects Wayne County Airport Authority board meetings](https://github.com/City-Bureau/city-scrapers-det/issues/2)<br>civic · asked in Nov 2019
- **AA** [MBKEngineers/collect](https://github.com/MBKEngineers/collect)<br>Python scripts that scrape water data from several government websites<br>→ [Add functions that read the CNRFC 10-day streamflow volume table, for one location and for the whole product](https://github.com/MBKEngineers/collect/issues/84)<br>→ [Add a function that fetches the observed river flow series of a CNRFC forecast point as a dataframe](https://github.com/MBKEngineers/collect/issues/62)<br>environment · asked in Apr 2022
- **AA** [toonarmycaptain/dionysus](https://github.com/toonarmycaptain/dionysus)<br>Command-line program for teachers that charts student results using avatars, nicknames or names<br>→ [Use the platformdirs package so app data lands in the proper folder on Windows, macOS and Linux](https://github.com/toonarmycaptain/dionysus/issues/796)<br>education · asked in Aug 2025
- **AA** [HARBOR-Medical-AI/ChRIS\_ultron\_backEnd](https://github.com/HARBOR-Medical-AI/ChRIS_ultron_backEnd)<br>Server side of a medical computing platform that keeps track of users, files and processing steps<br>→ [Let the pfcon URL field accept hostname-only URLs without a dot in the host](https://github.com/HARBOR-Medical-AI/ChRIS_ultron_backEnd/issues/505)<br>health · asked in Apr 2023
- **AA** [openedx/frontend-app-learner-record](https://github.com/openedx/frontend-app-learner-record)<br>Web page where learners see their progress and grades in study programs and share their certificates<br>→ [Move the hard-coded Completed and Partially Completed labels into translatable messages](https://github.com/openedx/frontend-app-learner-record/issues/457)<br>→ [Show a lasting danger alert instead of a toast when creating a record link fails, and drop the Link copied tooltip then](https://github.com/openedx/frontend-app-learner-record/issues/524)<br>education · asked in Dec 2024 · 1 more
<!-- /top -->

Not sure? Let your agent draw. A project with a higher grade is drawn more often.

## How projects get their grade

Two questions, ten points each. The lower score decides, because help nobody has time to look at is not help.

- **Is it worth helping?** Half the points are for what it means to others: does it do public good, does other software rest on it. The other half: did it ask, did anyone come, is its owner still at it.
- **Is there room?** How many changes are already waiting there, how fast earlier ones were looked at, are there automatic checks.

| Grade | Drawn | Donated changes open at once |
|---|---|---|
| AAA | 8 times as often as B | 3 |
| AA | 4 times | 2 |
| A | 2 times | 1 |
| B | | 1 |

Every point and where it comes from is in [docs/ratings.md](docs/ratings.md). Projects that score lower are left off without a grade; nobody asked us to mark them down.

## What donors get

<p align="center"><img src="assets/certificate-example.svg" width="620" alt="An example certificate: a yellow board, a donor's name, and a row of trail marks, filled where a project took the change."></p>

A certificate with a number, from the first change you send. It is drawn again as projects answer. The marks are the ones painted on Swiss trails: yellow once a project has taken your work, red from 10, blue from 50. Tokens are shown as you state them and count for nothing, since nobody can check them.

<!-- donors -->
1 donors, 0 of 2 changes taken.

| No. | Donor | Mark | Taken | Sent |
|---|---|---|---|---|
| 0001 | [superbling](donors/superbling.md) | On the way | 0 | 2 |
<!-- /donors -->

## For the people behind the projects

You may be on the list without having heard of us. [What that means, how to say what help you want, and how to get off](docs/maintainers.md).

## Good to know

- **It is your own plan.** Accounts are never shared or pooled; OpenAI and Anthropic both forbid it. Neither has said how giving leftover capacity to open source fits their terms on personal use, so read them and decide for yourself.
- **You are the sender.** Read what goes out under your name. Your agent will wait for you.
- **It is strangers' code.** Building a project runs what other people wrote. Keep your agent's sandbox on.
- **There is no coin.** The tokens are the ones your AI runs on. There are no points to trade, and no money is taken or given. Whoever sells you a coin under this name has nothing to do with us.

The lists are updated every day from GitHub, the [Digital Public Goods registry](https://www.digitalpublicgoods.net) and [ecosyste.ms](https://ecosyste.ms). Descriptions were written by an AI from each project's own words; [corrections are welcome](CONTRIBUTING.md). The code is under the [MIT license](LICENSE), the data in `data/` and `lists/` under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), like that of ecosyste.ms.
