# genisolist

`genisolist.ini` 格式有关文档、参考实现与公用配置。

## 简介

### 用途

`genisolist` 用于生成文件下载列表，输出在处理后会用在镜像站以及 MirrorZ 网页端以下地方：

- 镜像站的「获取下载链接」/「获取安装镜像」等页面：

    ![tuna-genisolist](assets/tuna-genisolist.png)

    ![ustc-genisolist](assets/ustc-genisolist.png)

- [MirrorZ 格式](https://github.com/mirrorz-org/mirrorz?tab=readme-ov-file#data-format-v17)中的 `info` 字段。根据镜像站提供的数据，渲染效果如下图：

    ![mirrorz-genisolist](assets/mirrorz-info.png)

### 文件格式

`genisolist.ini` 的格式类似于 INI，但是包含 `!include` 标记，用于引入其他文件。参考例子 [example.ini](./example.ini)。

```ini
# %main% contains mirror site specific settings

[%main%]
root = /tmp/genisolist/
urlbase = /

!include includes/distro.ini

!include includes/os/archlinux.ini
!include includes/app/vlc.ini
!include includes/app/github/rust-analyzer.ini
!include includes/font/adobe_source.ini
!include includes/font/github/*.ini
```

`!include` 采用[通配符格式](https://docs.python.org/3/library/glob.html)。对应的路径如果是相对路径，则是相对于该 ini 文件的路径。

在 `!include` 被处理后，其是一个与 Python 的 `configparser` 模块兼容的 INI 格式的配置文件。特别地，由于 INI 格式未规定布尔值，下文中的「布尔值」指代转换为小写后值为 `true` 或 `false` 的字符串，其他的值的行为未定义。

INI 格式由多个 **section** 组成，其中 `genisolist.ini` 中以 `%` 开头的 section 为特殊 section，目前定义的特殊 section 如下：

- `%main%`：存储镜像站的特定配置，目前包含 `root`（镜像根目录，默认为当前工作目录）和 `urlbase`（镜像站 URL 前缀，默认为 `/`）。
- `%distro%`（可选）：存储发行版排序的权重。可参考 [./includes/distro.ini](./includes/distro.ini)。早先的版本中这一部分的内容在 `%main%` 中。
- `%alias%`（可选）：仓库别名，格式类似如下：

    ```ini
    [%alias%]
    python = python-release
    ```

    每行的字段加上 `/` 之后会用于匹配 `location` 与 `pattern`（当 `pattern_use_name` 为 `false` 时）的**开头**，并按照字段值替换，以便仓库名与 genisolist 仓库存在差异的镜像站能够轻松使用仓库已有配置。例如，以上配置适用于配置文件中路径开头为 python，但本地实际路径为 python-release 的情况。`python` 字段会匹配以 `python/` 开头的 `location` 和 `pattern`，并替换为 `python-release/`。

    字段不允许重复。

其他以 `%` 开头的 section 会被忽略，在新版本的 genisolist 中可能会添加其他的特殊 section。

其他的 section 用于表示展示内容与文件匹配规则，section 的名称（即方括号内的内容）会被忽略，重复的 section 名称出现时的行为未定义。Section 中必须包含以下的字段：

- `distro`：显示名称（发行版名称、软件名称、字体名称等）。允许多个 section 使用相同的显示名称，最终显示时会合并。
- 单个 `location` 或一组 `location_{0..N-1}`（N 为数字，从 0 开始）：文件路径匹配的通配符（glob）规则，在参考实现中使用 `pathlib.Path.glob` 处理。生成器会根据 `root` 与 `location` 获取可能匹配的文件列表。
- `pattern`：文件路径正则表达式规则。路径不匹配的文件会被忽略。可以使用可选字段中的 `pattern_use_name` 切换为使用文件名（而非路径）匹配。正则表达式中允许使用捕获组特性（即使用括号包裹的部分），被捕获的部分可以在 `version`、`type`、`platform`、`key_by`、`sort_by` 中使用。与其他软件类似，`$0` 代表整个匹配的字符串，`$1` 代表第一个捕获组，以此类推。不存在的匹配组以空字符串处理。可以在 <https://regex101.com/> 测试正则表达式行为。

以下是可选字段。其中一个 *section* 可以由 `key_by` 字段划分为多个 *group*（默认整个 section 为一个 group），每个 group 内部稳定排序之后，能够输出的文件数量受到 `listvers` 限制。最后所有相同 `distro` 的 group 合并之后再次稳定排序。

- `listvers`：每个分组内部版本列出的文件数量，默认为 255 个。
- `version`：版本号信息。脚本会尝试使用符合版本语义的方式比较不同的版本号。
- `type`：文件类型，默认为空，应对 `version` 与 `platform` 字段无法覆盖的情况。
- `platform`：平台信息。脚本会根据平台的优先级（常见以及重要程度）对不同平台、相同版本的文件排序。
- `category`：分类，默认为 `os`，如果对应的文件为软件或者字体，则需要设置为 `app` 或 `font`。
- `key_by`：Section 内子分组关键字，默认不分组（整个分为一组）。
- `sort_by`：（逆序稳定）排序关键字，覆盖默认的排序规则。默认排序规则为按照以下值作为排序关键字逆序稳定排序：

    ```python
    [
        LooseVersion(file_item["version"]),
        get_platform_priority(file_item["platform"]),
        file_item["type"],
    ]
    ```

    `sort_by` 中的捕获组应被空白符分割。

- `pattern_use_name`：布尔值。默认为 `false`。如果为 `true`，则 pattern 的正则表达式规则只使用文件名，而非整个文件路径进行正则匹配。

被弃用的字段：

- `nosort`：使用 `sort_by` 字段设置为常量字符串代替（排序操作仍会进行，由于排序是逆序的，最终的列表会反过来）。

#### 国际化

配置文件使用 UTF-8。**基础字段使用中文**，可通过 `字段[en_US]` 提供英文翻译：

```ini
distro = Ubuntu 衍生版
distro[en_US] = Ubuntu flavors
type = 网络安装镜像
type[en_US] = Network installer
```

支持翻译的字段："distro", "version", "platform", "type"。

语言后缀不区分大小写，翻译后缀目前仅支持 `en_US`。缺少翻译时使用中文原文；描述模板保留 `$0`–`$9` 捕获组语义，捕获内容本身不翻译。

翻译不参与文件匹配、分组、版本数量限制或排序。同一 `(distro, category)` 的多个 section 可以共同提供名称翻译，但同一语言不能指定不同名称；此类冲突即使没有匹配文件也会报错。

### 输出格式

输出为 JSON，例如下：

```json
[
    {
        "distro": "archlinux",
        "category": "os",
        "urls": [
            {
                "name": "2024.05.01 (x86_64, CLI-only)",
                "url": "/archlinux/iso/latest/archlinux-2024.05.01-x86_64.iso",
                "size": 1073741824
            }
        ]
    }
]
```

其中的 `name` 字段，如果对应的文件有 `platform` 字段，那么格式为 `%s (%s%s)`：

- 第一个 `%s` 为 `version` 字段；
- 第二个 `%s` 为 `platform` 字段；
- 第三个 `%s` 为 `type` 字段，格式为 `, {type}`，如果为空则不显示。

如果没有 `platform` 字段，那么值为 `version` 字段。

每个 `urls` 条目还包含 `size` 字段，值为匹配文件的大小，类型为整数，单位为字节。该值从本地文件系统元数据读取，无需读取文件内容；如果匹配路径是符号链接，则返回其目标文件的大小。空文件的大小为 `0`。上例中的大小仅为示意，实际输出以本地文件为准。

如果符号链接的目标不存在，则记录警告并仅跳过这一项，不影响同一 section 的其他文件；`--strict` 模式下也如此。

#### 国际化

默认语言为 `zh_CN`，输出基础字段中的中文名称；`--lang zh_CN` 显式指定默认行为。`--lang en_US` 选择英文显示，缺少翻译时回退到中文；`--include-i18n` 额外输出 `distro_i18n` 和 `name_i18n` 字典（语言键为 `en_US`）。后两个选项可独立使用：

```sh
python3 genisolist.py example.ini
python3 genisolist.py example.ini --lang zh_CN
python3 genisolist.py example.ini --lang en_US
python3 genisolist.py example.ini --include-i18n
```

### 测试

项目提供了 `utils/check-config.py` 检查配置文件的正确性。使用方法如：

```shell
python3 utils/check-config.py includes/
```

如果参数是目录，则脚本会遍历目录下所有的 ini 文件，逐个尝试进行解析和检查；如果是单个文件，则只检查该文件。

### 公用配置目录结构

[`includes`](./includes/) 目录存储公用的配置文件，目前分为三类：

- [app](./includes/app/)：软件安装包对应配置
- [font](./includes/font/)：字体文件对应配置
- [os](./includes/os/)：操作系统镜像对应配置

其中类别下名为 `github` 的文件夹对应 [github-release](https://mirrorz.org/list/github-release) 收录的软件对应的配置，文件名为对应仓库的所有者（组织）。

## 使用

[genisolist.py](./genisolist.py) 为参考实现，用于从配置与本地文件系统输出以上的 JSON 格式。可以使用其 `process_ini()` 和 `gen_from_sections()` 用于整合镜像站点的其他设施，也可以直接运行，例如下：

```console
$ DEBUG=1 python genisolist.py example.ini
DEBUG:__main__:Location: archlinux/iso/latest/archlinux-*.iso
DEBUG:__main__:File: archlinux/iso/latest/archlinux-2024.05.01-x86_64.iso
DEBUG:__main__:Matched: ('2024.05.01', 'x86_64')
DEBUG:__main__:File item: {'path': 'archlinux/iso/latest/archlinux-2024.05.01-x86_64.iso', 'size': 1073741824, 'category': 'os', 'distro': 'Arch Linux', 'version': '2024.05.01', 'type': 'CLI-only', 'platform': 'x86_64', 'sort_weight': (LooseVersion ('2024.05.01'), 100, 'CLI-only')}
DEBUG:__main__:File: archlinux/iso/latest/archlinux-x86_64.iso
DEBUG:__main__:Not matched: /tmp/genisolist/archlinux/iso/latest/archlinux-x86_64.iso
DEBUG:__main__:Location: videolan-ftp/vlc/*/*/*
DEBUG:__main__:Location: videolan-ftp/vlc/*/*/*
DEBUG:__main__:Location: videolan-ftp/vlc-android/*/*
DEBUG:__main__:Location: videolan-ftp/vlc-iOS/*/*
DEBUG:__main__:Location: github-release/googlefonts/*/*/*
DEBUG:__main__:Location: github-release/googlefonts/noto-cjk/LatestRelease/*
DEBUG:__main__:Location: github-release/googlefonts/noto-emoji/LatestRelease/*
DEBUG:__main__:Location: github-release/googlefonts/noto-fonts/LatestRelease/*
[{"distro": "Arch Linux", "category": "os", "urls": [{"name": "2024.05.01 (x86_64, CLI-only)", "url": "/archlinux/iso/latest/archlinux-2024.05.01-x86_64.iso", "size": 1073741824}]}]
```

输出为 JSON 格式的字符串，可以使用 `jq` 等工具做后续处理。对于本地测试，可以使用 [utils/rsync-stub-generator.py](utils/rsync-stub-generator.py) 从镜像站获取文件，并在本地生成一致的目录结构：

```shell
python utils/rsync-stub-generator.py rsync://rsync.mirrors.ustc.edu.cn/archlinux --dist /tmp/genisolist/archlinux
```

如果只想试运行部分配置，可用 `-T`（`--test`）指定一个或多个 `distro`。名称按配置中的原文精确匹配，含空格时请加引号。即使设置了 `--lang en_US`，也仍用翻译前的名称。每个名称对应的所有 section 都会参与匹配，别名和排序规则保持不变。名称不存在时会报错，名称存在但没有匹配文件时不会输出该项。

```shell
python3 genisolist.py example.ini -T "Arch Linux" VLC
```

没有本地镜像时，可先给占位文件生成器传入镜像站的 rsync 根地址、`--ini` 和 `-T`。将 `--dist` 指向测试配置中 `%main%` 的 `root`，建议使用独立的空目录。以下命令只获取目录清单，之后修改规则可重复运行第二条命令：

```shell
python3 utils/rsync-stub-generator.py rsync://rsync.mirrors.ustc.edu.cn/ --ini example.ini -T "Arch Linux" --dist /tmp/genisolist
python3 genisolist.py example.ini -T "Arch Linux"
```

生成器会应用别名，取每个 `location` 首个通配符之前的固定目录，合并重复或互相包含的目录后递归列出文件。为避免列出整个站点，路径必须以固定的镜像目录开头。占位文件大小为 0。

对于镜像站点，推荐使用 **git submodule** 的方式引入本仓库：

- 添加 submodule：

    ```shell
    git submodule add https://github.com/mirrorz-org/genisolist.git mirrorz-genisolist
    ```

- 首次使用：

    ```shell
    git submodule update --init --recursive
    ```

- 在有需要时更新版本：

    ```shell
    git submodule update --recursive --remote
    ```

同时镜像站点自行维护最外层的 ini 配置文件，假设在仓库根目录下的 `genisolist.ini`：

```ini
[%main%]
root = /data/
urlbase = /

# 导入 mirrorz/genisolist 的子配置
!include mirrorz-genisolist/includes/distro.ini
!include mirrorz-genisolist/includes/os/archlinux.ini
!include mirrorz-genisolist/includes/app/vlc.ini
!include mirrorz-genisolist/includes/app/github/rust-analyzer.ini
!include mirrorz-genisolist/includes/font/adobe_source.ini

# 导入镜像站自己维护的子配置
!include genisolist/os/example.ini

# 镜像站也可以直接写 section
[some-distro]
distro = Some Distro
# ...
```

