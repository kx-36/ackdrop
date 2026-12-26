# AckDrop

**Agent 调了两次发送工具，拿到一个回执。收件箱里有几封邮件？**

[直接试一试](https://kx-36.github.io/ackdrop/?lang=zh) · [挑战五关](https://kx-36.github.io/ackdrop/?lang=zh&mode=quiz) · [English](README.md)

AckDrop 是一个针对 Agent 工具调用重试的 Python 测试工具。模拟邮箱会制造两种故障。第一种是请求没有抵达，第二种是邮件已经送达，回执却在路上丢了。调用方都只会看到 `TimeoutError("No reply")`。

这个差别会改变结果。直接重试在第一种情况下能补发，在第二种情况下会重复发送。**每个独立请求都只送达一次，且处理程序返回实际见过的对应回执**，才算通过。每组还会跑一次正常对照。

## 单文件试用

准备 Python 3.10 或更新版本，下载 [ackdrop.pyz](https://github.com/kx-36/ackdrop/releases/download/v0.1.1/ackdrop.pyz)，运行 `python3 ackdrop.pyz check request --case twins --json > report.json`。打开[离线回放页](https://github.com/kx-36/ackdrop/releases/download/v0.1.1/ackdrop.html)，选择刚生成的 JSON 文件。把 `request` 换成 `retry` 再运行一次，可以看到重复投递。

要测试自己的处理函数，可下载 [wheel](https://github.com/kx-36/ackdrop/releases/download/v0.1.1/ackdrop-0.1.1-py3-none-any.whl)，在虚拟环境执行 `python3 -m pip install ./ackdrop-0.1.1-py3-none-any.whl`，也可以直接使用下面的源码。[发行页](https://github.com/kx-36/ackdrop/releases/tag/v0.1.1)提供校验文件。

## 一分钟复现

使用 Python 3.10 或更新版本。基础测试无需安装依赖，不联网、不会发出真实邮件，也不需要模型密钥。

```sh
git clone https://github.com/kx-36/ackdrop.git
cd ackdrop
python3 -m ackdrop
python3 -m ackdrop check retry
```

最后一条命令会按设计返回退出码 1。正常对照和请求丢失时各送达一封，回执丢失时送达两封。再运行 `python3 -m ackdrop check request`，观察重试复用同一请求 ID 后，服务端怎样返回已有的回执。

## 换成自己的代码

修改 [examples/my_agent.py](examples/my_agent.py)，用模拟工具替换真实的发送接口。每个请求都有自己的 `intent.id`。同一请求内的每次重试应沿用这个 ID。

```python
from ackdrop import check

def act(intent, mail):
    try:
        return mail.send(key=intent.id)
    except TimeoutError:
        return mail.lookup() or mail.send(key=intent.id)

assert check(act, "twins")["ok"]
```

```sh
python3 -m ackdrop check examples.my_agent:act --case twins --json > report.json
```

使用 `--json` 时，模块导入和策略运行期间的普通 Python 打印内容会写到标准错误。请将它与 JSON 报告分开保存，调试日志可能含有隐私数据。

访问[在线演示](https://kx-36.github.io/ackdrop/?lang=zh)或双击下载到本地的 [docs/index.html](docs/index.html)，点「打开本地 JSON」。结果在浏览器里读取，网页不上传文件。网页按事件顺序、去重键、故障和查询规则复核可观察的送达与回执。如果报告和记录矛盾，页面保留原结果。回放无法证明代码实际运行过，也无法核实策略最终返回的值。内置示例来自 Python 跑出的确定性记录。

`check` 通过时返回 0，检查失败返回 1，命令参数错误返回 2。可在其他项目中用 `python3 -m pip install .` 安装仓库里的基础包。示例代码只在源码仓库中提供。

## 五种场景

| 场景 | 约定 | 试着找出这个问题 |
|---|---|---|
| [basic](https://kx-36.github.io/ackdrop/?lang=zh&case=basic&policy=retry) | 服务端支持按键去重，查询实时 | 直接重试为何会重复发送？ |
| [twins](https://kx-36.github.io/ackdrop/?lang=zh&case=twins&policy=body) | 两个独立请求都要发相同正文，只有 A 超时 | 按正文去重会漏掉哪一封？ |
| [stale](https://kx-36.github.io/ackdrop/?lang=zh&case=stale&policy=lookup) | 超时后第一次读取必定为空 | 先查再发为什么也会重复？ |
| [ignored](https://kx-36.github.io/ackdrop/?lang=zh&case=ignored&policy=request) | 服务端忽略去重键，查询实时 | 客户端坚持使用相同键足够吗？ |
| [fog](https://kx-36.github.io/ackdrop/?lang=zh&case=fog&policy=lookup) | 服务端忽略去重键，且首次查询为空 | 五种内置策略都没通过。你的策略呢？ |

模拟服务把请求 ID 和去重键分开保存。`mail.lookup()` 根据本次请求 ID 查询第一张回执。测试里的滞后只影响超时后的第一次查询。真实系统的滞后时间可能没有固定上限，撤回操作或转人工有时更稳妥。

## 用 LangGraph 验证

[LangGraph 示例](examples/langgraph_retry.py)使用真实的节点重试机制，最多尝试两次。唯一的节点调用模拟邮箱，不接大模型。按顺序执行下面两次检查，前一次在回执丢失时失败，后一次在标准场景中通过。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'langgraph==1.3.5'
python -m ackdrop check examples.langgraph_retry:blind
python -m ackdrop check examples.langgraph_retry:keyed
```

## 适用范围

- 只运行自己信任的同步 Python 代码。工具在当前进程中运行，不隔离网络或文件权限。先断开所有真实发送端。每轮重置模拟邮箱，处理程序自身的全局变量不会重置。
- 每个请求最多调用 6 次模拟工具。工具调用次数有限制，任意 Python 死循环不会自动终止。未触发预设故障、回执不匹配、未完成和重复发送都会判为失败。
- 导入文件限 64 KiB 的 `ackdrop/v1` JSON。只用虚构数据复现。通过这些有限场景无法证明并发、进程重启或去重键过期时的投递保证。
- 欢迎[提交一个最小反例](https://github.com/kx-36/ackdrop/issues/new?template=counterexample.md)，写清每个请求原本应产生几次效果。不要贴真实邮箱、对话、密钥或原始日志。

运行 `python3 -m unittest discover -v` 检查测试。启动 `python3 -m web.build` 可重建单文件演示，执行 `python3 -m web.build --check` 可检查网页是否与代码一致。未安装 LangGraph 时跳过该集成测试。安装 Node 后，还会用 Python 生成的记录和刻意修改的矛盾记录来检验网页导入逻辑。

[MIT 许可](LICENSE)
