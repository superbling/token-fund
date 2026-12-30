# How projects are rated

English · [简体中文](ratings.zh-CN.md)

Two scores, ten points each. The lower one decides the grade. The sum is done by [`signpost/rate.py`](../signpost/rate.py) from the facts in [`data/facts.jsonl`](../data/facts.jsonl), so anyone can do it again by hand. The points of every project are in [`data/signpost.json`](../data/signpost.json).

## Is it worth helping?

| | Points |
|---|---|
| **Does it matter to others?** On the Digital Public Goods registry, or a million repositories depend on it | 5 |
| 100,000 repositories depend on it | 4 |
| 10,000 depend on it, or it does public good in one of the fields below | 3 |
| 1,000 depend on it | 2 |
| **Is it on its own?** Nobody from outside sent a change in a year | 2 |
| One or two people did, or one person alone can release it | 1 |
| **Did it ask?** A “help wanted” issue has been open for a year or more | 2 |
| One has been open for less than a year | 1 |
| **Is its owner still there?** A person has worked on it in the last 90 days | 1 |

Half the points ask whether the project matters to anyone but its owner. One that has not been shown to can get no further than A, however lonely it is.

The fields are health, education, science, culture, environment, accessibility, civic and safety. The test is one question: would people who never see this software be better off because it works? An AI answers it from the project's own description, and the answer is kept in [`data/described.json`](../data/described.json), where anyone can correct it.

## Is there room?

| | Points |
|---|---|
| **How many changes are waiting for review?** One or none | 4 |
| Two or three | 3 |
| Four to nine | 2 |
| Ten to 24 | 1 |
| **What becomes of people from outside?** Of those who sent changes in the last year, 60% had them merged within 30 days | 4 |
| 40% | 3 |
| 20%, or fewer than three came, so there is no telling | 2 |
| Some | 1 |
| **Has it automatic checks?** | 1 |
| **Does it say how to contribute?** | 1 |

Each person counts once, however many changes they sent, since a regular with a dozen says little about how somebody new will fare. They count as merged when at least half of their changes were, within the 30 days.

## From points to grades

| Lower score | Grade | Drawn |
|---|---|---|
| 8 or more | AAA | 8 times as often as B |
| 6 or 7 | AA | 4 times |
| 4 or 5 | A | 2 times |
| 2 or 3 | B | |
| less | not listed, and not published as a grade | |

A project that answers soon is drawn four times as often as others of its grade. That is one where somebody worked in the last two weeks, at most five changes are waiting for review, and more than half of the people from outside who sent changes in the last year had them merged within 30 days.

A project is not listed at all if it has no open source license, takes no changes from outside, has been archived, or no person has worked on it for 90 days.

Nor is one that

- does not want help made with AI. Where a project says anything about AI, its words are read before anyone is sent there, and read again when they change
- is made for its owner's own use: a portfolio, exercises, private scripts
- belongs to a business that can pay for the work
- has to do with cryptocurrency

## What the numbers cannot tell

- “From outside” means someone who is not the owner, is not shown by GitHub as a member, and has never merged anything there. People with hidden membership who never merge are counted as outsiders.
- For very busy projects only the last 100 pull requests are read. “Nobody came in a year” is said only when those cover the year.
- A grade says nothing about a single job. Each “help wanted” issue is read and held against the code before it is offered, and most are left out: see [CONTRIBUTING.md](../CONTRIBUTING.md). Code moves on, so donors look again before they start.
- Stars play no part, since they can be bought.
