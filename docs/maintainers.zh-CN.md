# 给项目的主人

[English](maintainers.md) · 简体中文

## 我的项目怎么会在这里？

下面几种原因之一：你给问题挂了“求助”（help wanted）标签，却没什么人来；你的项目在数字公益产品登记册上，或者话题里写着一项公益事业；或者很多软件依赖它，而只有你一个人能发新版。我们知道的，都是 GitHub 上公开的。[这是谁办的](../README.zh-CN.md#先说清楚)，写在首页。

## 接下来会发生什么？

某个 AI 额度用不完的人可能抽到你的项目，挑一个挂着“求助”的问题去做，然后交给你一份代码。交的是一个真人：看过代码，或者听 AI 讲明白了才点的头；办这件事的人自己捐的，也可能是先给这一类活点过头，换一个 AI 查过再交。末尾写明是哪一种、用了哪种 AI。同时开着的这种提交最多一到三份，手上的没看完，不会再来新的。

你不欠谁一个答复。东西不好，关掉就是。

## 写明你想要哪种帮助

捐的人只做挂着“求助”（help wanted）标签的问题；想分开的话，也可以挂 `token-fund`。不是真愿意让别人做的，就把标签撤掉。

想定条件，就在项目里放一个 `.github/token-fund.yml`，每一行都可以不写：

```yaml
welcome: yes        # 写 no，就不再派人来
at once: 2          # 捐来的代码同时最多开着几份
model: flagship     # flagship 旗舰模型，middle 中档以上，any 都行
donor: yellow       # start、yellow、red、blue：捐的人至少要有哪种路标
```

放了这个文件的项目，被抽到的机会是同级的两倍；[答复快的](ratings.zh-CN.md#从分数到等级)，是四倍。

后两行的区别：用的什么模型是捐的人自己报的，谁也查不了；路标查得到，数的是 GitHub 上真被收下的份数，黄标一份，红标十份，蓝标五十份。

别的要求写在参与指南或 `AGENTS.md` 里，捐的人的 AI 两样都会读。放了 [`AGENTS-CONTRIBUTING.md`](https://github.com/matipojo/agents-contributing/blob/main/SPEC.md) 的也照办，那是一个开放的格式，能把哪类活、哪些文件不许碰说得更细。

## 我的问题怎么没被派出去？

每个挂着“求助”的问题，上名单之前都由 AI 先读一遍，再对一遍你的代码，陌生人没法独自做完的不上。你那条的结论在 [`data/triaged.json`](../data/triaged.json)，旁边的 `found` 写着代码里看到了什么；早就做完的，一般会写明是哪次提交：

| 结论 | 怎么改变它 |
|---|---|
| `decision` 等你拿主意 | 在问题里写明你的决定 |
| `unclear` 说得太少 | 写明该变成什么样、怎么看出来做对了 |
| `stale` 已经过时 | 关掉它，或者说一声还算数 |
| `big` 活太大 | 先拆一小块出来，单开一个问题 |
| `access` 缺条件 | 没办法，要用到捐的人没有的设备、数据或人 |

问题一有改动，就会重新读。

## 挂出你的等级

```md
[![Token Fund](https://raw.githubusercontent.com/superbling/token-fund/main/badges/<owner>/<project>.svg)](https://github.com/superbling/token-fund)
```

全部小写。等级变了，牌子跟着变。

## 从名单上撤下来

做到任何一条，下一次每日更新就撤：

- 给项目加上话题 `no-token-fund`，或者在 `.github/token-fund.yml` 里写 `welcome: no`
- 在参与指南里，或者就在那个问题里，写明不收 AI 帮着做的东西
- [在这里提一个问题](https://github.com/superbling/token-fund/issues/new?template=off.yml)

## 不在名单上？

给一个问题挂上“help wanted”。有开源许可证的项目里，做了三年以上、200 star 以内的会自动被找到；话题里写着公益事业的（比如 `civic-tech`、`healthcare`、`accessibility`），多大都会被找到。别的需要人手的项目，你自己或者用它的人都可以[推荐上来](https://github.com/superbling/token-fund/issues/new?template=on.yml)。
