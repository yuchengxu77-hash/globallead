# 10 万条合成企业演示数据

这是 **100,000 条算法生成的虚构企业记录**，用于界面演示、本地检索与分页测试。所有企业名称都以 `SYNTHETIC DEMO` 开头，所有域名均使用保留后缀 `.example`。

**没有抽取真实企业库，没有联系人、邮箱、电话、交易记录或 DeepSeek/API 密钥。不得把这些记录展示为真实客户、已核验企业或采购意向。**

## 文件

- [globallead-demo.sqlite3.gz](globallead-demo.sqlite3.gz)：压缩 SQLite 演示数据库。
- [manifest.json](manifest.json)：行数、完整性检查、字段分布、文件大小和 SHA-256。
- [preview.json](preview.json)：前 5 条记录，可直接在 GitHub 查看。
- [generate.py](generate.py)：仅使用 Python 标准库的完整生成脚本。

## 使用

需要 Python 3.11 或更高版本。下载数据库压缩包后，在本目录运行：

```sh
python -c "import gzip, shutil; f=gzip.open('globallead-demo.sqlite3.gz','rb'); o=open('globallead-demo.sqlite3','wb'); shutil.copyfileobj(f,o); f.close(); o.close()"
python -c "import sqlite3; c=sqlite3.connect('file:globallead-demo.sqlite3?mode=ro',uri=True); print(c.execute('SELECT COUNT(*) FROM companies').fetchone()); print(c.execute('SELECT name,country,industry,product FROM companies LIMIT 5').fetchall())"
```

也可用 DB Browser for SQLite 等工具打开解压后的数据库。

重新生成：

```sh
python generate.py
```

## 数据约定

`companies` 表包含 `id`、`company_id`、`name`、`country`、`industry`、`product`、`domain`、`source_tag`、`is_synthetic`、`identity_status`、`ai_allowed`、`crm_write`。

每条记录固定 `source_tag=synthetic_demo`、`is_synthetic=1`、`identity_status=unverified`、`ai_allowed=0`、`crm_write=0`，通过 SQLite CHECK 约束防止误改为正式资格。国家与行业分布是演示构造，不代表真实市场。

这是独立可下载的数据包，**本次没有将它导入线上 QA、生产数据库或直接接入 V8 页面**，也不冒充现有 DuckDB/PostgreSQL 运行库的兼容替代。代码仓库继续忽略真实数据库、备份和私密配置，仅对这一个合成压缩数据库明确放行。
