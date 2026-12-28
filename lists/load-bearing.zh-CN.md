# 一个人撑着的底层库

很多软件都依赖它，却只有一个人能发新版。 先按等级排，同级的谁等得久谁在前。 [English](load-bearing.md)

- **AA** [taiki-e/pin-project-lite](https://github.com/taiki-e/pin-project-lite)<br>无需重依赖、安全处理 Rust 结构体固定字段的小工具<br>→ [在文档里写一节，说明这个宏已知的限制和各自的绕过办法](https://github.com/taiki-e/pin-project-lite/issues/50)<br>2021 年 1 月开始求助
- **AA** [mmastrac/linktime](https://github.com/mmastrac/linktime)<br>在 main 之前运行代码并汇集分散数据的 Rust 宏<br>→ [用公开的 getsectiondata 写一个查找 macOS 自定义段的小封装，替掉未公开的写法](https://github.com/mmastrac/linktime/issues/453)<br>2026 年 5 月开始求助
- **AA** [yogthos/markdown-clj](https://github.com/yogthos/markdown-clj)<br>在 Clojure 程序里把 Markdown 转成网页<br>→ [加一个选项，按元素种类附加 HTML 属性，比如给所有链接加上 rel=nofollow](https://github.com/yogthos/markdown-clj/issues/201)<br>→ [默认拦住链接里 javascript: 之类的危险地址，并允许使用者放行更多协议](https://github.com/yogthos/markdown-clj/issues/188)<br>2017 年 4 月开始求助 · 还有 1 件
- **AA** [mglaman/phpstan-drupal](https://github.com/mglaman/phpstan-drupal)<br>让 PHPStan 代码检查工具能理解 Drupal 代码<br>→ [实体映射里可以登记各 bundle 的类，并和实体类一起作为联合类型返回](https://github.com/mglaman/phpstan-drupal/issues/274)<br>→ [补写文档：怎样用泛型让 referencedEntities 返回正确的实体类型](https://github.com/mglaman/phpstan-drupal/issues/490)<br>2021 年 12 月开始求助
- **A** [nfrasser/linkifyjs](https://github.com/nfrasser/linkifyjs)<br>在纯文本中找出网址、邮箱、话题和提及并变成可点链接<br>→ [加一个选项，让话题标签只在词的边界处识别，test\#foo 这类夹在词中间的不算](https://github.com/nfrasser/linkifyjs/issues/521)<br>→ [把日文括号「」『』【】加入链接识别的括号配对逻辑](https://github.com/nfrasser/linkifyjs/issues/408)<br>2022 年 11 月开始求助
- **A** [RicoSuter/Namotion.Reflection](https://github.com/RicoSuter/Namotion.Reflection)<br>在运行时读取 .NET 代码的类型信息和说明<br>→ [让这个反射库能读出元组里每一项的名字，例如具名元组中的 First 和 Second](https://github.com/RicoSuter/Namotion.Reflection/issues/81)<br>2021 年 6 月开始求助
- **B** [seanmonstar/reqwest](https://github.com/seanmonstar/reqwest)<br>让 Rust 程序收发网络请求<br>→ [在 wasm 客户端中，响应地址为空或解析失败时改用请求地址](https://github.com/seanmonstar/reqwest/issues/2489)<br>2024 年 12 月开始求助
- **B** [RobertCraigie/pyright-python](https://github.com/RobertCraigie/pyright-python)<br>用 Python 的方式安装和运行 Pyright 类型检查器<br>→ [让强制版本的环境变量支持填 github，直接用类型检查器在 GitHub 上的最新代码](https://github.com/RobertCraigie/pyright-python/issues/227)<br>2023 年 11 月开始求助

2026-12-28
