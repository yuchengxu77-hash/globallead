# 02B-4S 本地依赖清单

采集容器操作系统与 TLS 依赖

```text
Python 3.12.16
OpenSSL 3.5.7 9 Jun 2026 (Library: OpenSSL 3.5.7 9 Jun 2026)
adduser	3.152
apt	3.0.4
base-files	13.8+deb13u7
base-passwd	3.6.7
bash	5.2.37-2+b10
bsdutils	1:2.41.5-0+deb13u1
ca-certificates	20250419+deb13u1
coreutils	9.7-3
dash	0.5.12-12
debconf	1.5.91
debian-archive-keyring	2025.1
debianutils	5.23.2
diffutils	1:3.10-4
dpkg	1.22.22
findutils	4.10.0-3
gcc-14-base:amd64	14.2.0-19
grep	3.11-4
gzip	1.13-1+deb13u1
hostname	3.25
init-system-helpers	1.69~deb13u1
libacl1:amd64	2.3.2-2+b1
libapt-pkg7.0:amd64	3.0.4
libattr1:amd64	1:2.5.2-3
libaudit-common	1:4.0.2-2+deb13u1
libaudit1:amd64	1:4.0.2-2+deb13u1
libblkid1:amd64	2.41.5-0+deb13u1
libbsd0:amd64	0.12.2-2
libbz2-1.0:amd64	1.0.8-6
libc-bin	2.41-12+deb13u4
libc6:amd64	2.41-12+deb13u4
libcap-ng0:amd64	0.8.5-4+b1
libcap2:amd64	1:2.75-10+deb13u1+b3
libcrypt1:amd64	1:4.4.38-1
libdb5.3t64:amd64	5.3.28+dfsg2-9
libdebconfclient0:amd64	0.280
libffi8:amd64	3.4.8-2
libgcc-s1:amd64	14.2.0-19
libgdbm6t64:amd64	1.24-2
libgmp10:amd64	2:6.3.0+dfsg-3
libhogweed6t64:amd64	3.10.1-1
liblastlog2-2:amd64	2.41.5-0+deb13u1
liblz4-1:amd64	1.10.0-4
liblzma5:amd64	5.8.1-1+deb13u2
libmd0:amd64	1.1.0-2+b1
libmount1:amd64	2.41.5-0+deb13u1
libncursesw6:amd64	6.5+20250216-2
libnettle8t64:amd64	3.10.1-1
libpam-modules:amd64	1.7.0-5
libpam-modules-bin	1.7.0-5
libpam-runtime	1.7.0-5
libpam0g:amd64	1.7.0-5
libpcre2-8-0:amd64	10.46-1~deb13u3
libreadline8t64:amd64	8.2-6
libseccomp2:amd64	2.6.0-2
libselinux1:amd64	3.8.1-1
libsemanage-common	3.8.1-1
libsemanage2:amd64	3.8.1-1
libsepol2:amd64	3.8.1-1
libsmartcols1:amd64	2.41.5-0+deb13u1
libsqlite3-0:amd64	3.46.1-7+deb13u2
libssl3t64:amd64	3.5.7-1~deb13u3
libstdc++6:amd64	14.2.0-19
libsystemd0:amd64	257.13-1~deb13u1
libtinfo6:amd64	6.5+20250216-2
libudev1:amd64	257.13-1~deb13u1
libuuid1:amd64	2.41.5-0+deb13u1
libxxhash0:amd64	0.8.3-2
libzstd1:amd64	1.5.7+dfsg-1
login	1:4.16.0-2+really2.41.5-0+deb13u1
login.defs	1:4.17.4-2
mawk	1.3.4.20250131-1
mount	2.41.5-0+deb13u1
ncurses-base	6.5+20250216-2
ncurses-bin	6.5+20250216-2
netbase	6.5
openssl	3.5.7-1~deb13u3
openssl-provider-legacy	3.5.7-1~deb13u3
passwd	1:4.17.4-2
perl-base	5.40.1-6+deb13u1
readline-common	8.2-6
sed	4.9-2+deb13u1
sqv	1.3.0-3+b2
sysvinit-utils	3.14-4
tar	1.35+dfsg-3.1
tzdata	2026f-0+deb13u1
util-linux	2.41.5-0+deb13u1
zlib1g:amd64	1:1.3.dfsg+really1.3.1-1+b1
```

03C 业务 Worker 镜像 Python 依赖

```text
alembic==1.20.1
amqp==5.4.2
annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
argon2-cffi==25.1.0
argon2-cffi-bindings==26.2.0
billiard==4.3.2
celery==5.7.0
certifi==2026.10.23
cffi==2.1.1
charset-normalizer==3.5.2
click==8.5.1
click-didyoumean==0.3.1
click-plugins==1.1.1.2
click-repl==0.4.1
courlan==1.5.0
dateparser==1.5.1
dnspython==2.9.2
email-validator==2.4.0
fastapi==0.165.0
filelock==4.2.12
greenlet==3.5.6
h11==0.16.0
htmldate==1.11.0
idna==3.20
jusText==3.0.2
kombu==5.7.0
lxml==6.1.3
lxml_html_clean==0.4.6
Mako==1.4.3
MarkupSafe==3.0.4
opentelemetry-api==1.45.2
packaging==26.3
pip==25.0.1
prompt_toolkit==3.0.53
psycopg==3.3.9
psycopg-binary==3.3.9
pwdlib==0.4.2
pycparser==3.12
pydantic==2.14.4
pydantic_core==2.50.5
python-dateutil==2.9.0.post0
pytz==2026.6
redis==8.1.0
regex==2026.11.19
requests==2.34.2
requests-file==3.0.1
six==1.17.0
SQLAlchemy==2.0.58
starlette==1.10.0
tldextract==5.4.0
trafilatura==2.3.1
typing_extensions==4.16.0
typing-inspection==0.4.5
tzlocal==5.4.5
urllib3==2.8.0
uvicorn==0.54.0
vine==5.1.0
wcwidth==0.9.4
```

依赖清单来自运行中的隔离镜像。前端使用 `package-lock.json` 和 `npm ci`。Python 依赖清单部分仍使用版本范围，Docker 基础镜像仍使用浮动标签，当前实测版本不能替代发布锁定。后端测试装有 HTTPX 0.28.1，业务 Worker 镜像未装 HTTPX。采集镜像使用 Python 标准库和系统 OpenSSL，Python 3.12.16、OpenSSL 3.5.7。PostgreSQL 17.12、Redis Server 7.4.12。未下载或上传任何真实网站内容。
