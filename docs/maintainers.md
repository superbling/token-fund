# For the people behind the projects

English · [简体中文](maintainers.zh-CN.md)

## Why is my project here?

One of these reasons: you put a “help wanted” label on an issue and few people came; your project is on the Digital Public Goods registry, or names a public cause among its topics; or much software depends on it and you alone can release it. Everything we know about it is public on GitHub.

## What will happen?

Someone with capacity left on their AI plan may draw your project, work on one of your “help wanted” issues, and send you a pull request. It comes from a person, who has read it, and it says which AI helped. Only one to three such changes are ever open with you at once, and none come while yours are waiting.

You owe nobody an answer. If a change is no good, close it.

## Say what help you want

- Keep the “help wanted” label on issues that are really open to others, and take it off the rest. Donors work on nothing else.
- To be exact about it, put a file named `AGENTS-CONTRIBUTING.md` in your project. It says which kinds of help are welcome, how many at once, and what must not be touched. The [format](https://github.com/matipojo/agents-contributing/blob/main/SPEC.md) was not made by us. Donors read it, and where it asks for less than we would send, they keep to it.

## Why is my issue not offered?

An AI reads every “help wanted” issue before it goes on the list, holds it against your code, and leaves out those a stranger could not finish alone. The verdict on yours is in [`data/triaged.json`](../data/triaged.json), and `found` beside it says what the code showed: for a job that was settled long ago, usually the commit.

| Verdict | What would change it |
|---|---|
| `decision` | Say in the issue what you have decided |
| `unclear` | Say what should happen and how one can tell it works |
| `stale` | Close it, or say that it still holds |
| `big` | Split off a first piece as an issue of its own |
| `access` | Nothing; it needs hardware, data or people a donor does not have |

Any change to the issue has it read again.

## Show your grade

```md
[![Token Fund](https://raw.githubusercontent.com/superbling/token-fund/main/badges/<owner>/<project>.svg)](https://github.com/superbling/token-fund)
```

All lower case. It changes when your grade does.

## Get off the list

Any one of these, and you are off with the next daily update:

- add the topic `no-token-fund` to your project
- say in your contributing guide, or in the issue itself, that you do not take help made with AI
- [open an issue here](https://github.com/superbling/token-fund/issues/new?template=off.yml)

## Not on the list?

Label an issue “help wanted”. Projects with an open source license are found by themselves if they have been kept for three years or more and have up to ten stars, or, at any size, if their topics name a public cause (`civic-tech`, `healthcare`, `accessibility` and so on). Anything else that needs hands can be [put forward](https://github.com/superbling/token-fund/issues/new?template=on.yml), by you or by someone who relies on it.
