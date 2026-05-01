# Carto to Arnis 使用教程

这个项目用于把《Cities: Skylines II》里 Carto 导出的路网和建筑 GeoJSON 转成 Arnis 能读取的 OSM JSON，然后用 Arnis 生成 Minecraft 世界。

当前脚本会处理：

- `Network_Centerline.json`：道路、铁路、水路中心线。
- `Building_Boundary.json`：建筑轮廓。
- 输出 `arnis_osm.json`：给 Arnis 的 `--file` 参数使用。

## 需要准备的软件

### 1. Python

需要 Python 3.10 或更高版本。

检查是否可用：

```powershell
python --version
```

如果 Windows 上没有 `python` 命令，也可以试：

```powershell
py --version
```

### 2. Carto

Carto 是《Cities: Skylines II》的空间数据导出 Mod。

官方项目页：

https://github.com/taipei-native/Carto

官方说明里写明 Carto 通过 Paradox Mods 分发，可以从游戏内 Mod 浏览器、Paradox Mods 网站或 Skyve 安装。

Carto 导出的默认目录一般是：

```text
C:\Users\<你的用户名>\AppData\LocalLow\Colossal Order\Cities Skylines II\ModsData\Carto
```

### 3. Arnis

Arnis 用于把 OSM/地理数据生成 Minecraft 世界。

官方下载来源：

- https://arnismc.com
- https://github.com/louis-e/arnis/releases

截至 2026-05-01，GitHub Releases 上的最新版本是 v2.6.0。下载 Windows 版时通常选择 `arnis-windows.exe`。

不要从非官方站点下载 Arnis。

### 4. Minecraft Java / PrismLauncher

建议先在 Minecraft 里创建一个空世界，比如 `carto_world`，进入一次后退出游戏。之后把 Arnis 输出到这个具体世界目录。

PrismLauncher 的世界目录通常类似：

```text
C:\Users\<你的用户名>\AppData\Roaming\PrismLauncher\instances\<实例名>\minecraft\saves\carto_world
```

注意：不要把 Arnis 输出到 `saves` 根目录，必须输出到具体世界文件夹。

## 第一步：用 Carto 导出 GeoJSON

在《Cities: Skylines II》中：

1. 加载你的存档。
2. 打开 Options。
3. 在侧边栏选择 Carto。
4. 在 General 里选择导出格式为 GeoJSON。
5. 在 Feature 里勾选道路/网络和建筑。
6. 点击 Export Files。

把导出的这两个文件复制到本项目目录：

```text
Network_Centerline.json
Building_Boundary.json
```

本项目目录示例：

```text
C:\My\Project\minecraft
```

## 第二步：转换成 Arnis 输入文件

在 PowerShell 进入项目目录：

```powershell
cd C:\My\Project\minecraft
```

运行转换：

```powershell
python carto_to_arnis.py --roads Network_Centerline.json --buildings Building_Boundary.json --output arnis_osm.json --bbox-out arnis_bbox.txt
```

如果你的电脑用的是 `py`：

```powershell
py carto_to_arnis.py --roads Network_Centerline.json --buildings Building_Boundary.json --output arnis_osm.json --bbox-out arnis_bbox.txt
```

成功后会看到类似输出：

```text
wrote: arnis_osm.json
nodes: 57613
ways: 1198
roads: 749
buildings: 449
arnis bbox: -0.064837946,-0.064408906,0.066602622,0.064405975
```

其中 `arnis bbox` 后面的值很重要，下一步要传给 Arnis 的 `--bbox` 参数。

如果用了 `--bbox-out arnis_bbox.txt`，bbox 也会写到 `arnis_bbox.txt`。

## 第三步：准备 Minecraft 世界目录

推荐流程：

1. 打开 Minecraft。
2. 新建一个世界，比如叫 `carto_world`。
3. 进入世界一次。
4. 退出世界并关闭 Minecraft。
5. 确认存在这个文件：

```text
C:\Users\<你的用户名>\AppData\Roaming\PrismLauncher\instances\<实例名>\minecraft\saves\carto_world\level.dat
```

如果 Arnis 提示：

```text
Level.dat not found
```

通常说明 `--output-dir` 指错了。它应该指向 `...\saves\carto_world`，不是 `...\saves`。

## 第四步：运行 Arnis

假设：

- `arnis-windows.exe` 和 `arnis_osm.json` 都在 `C:\My\Project\minecraft`。
- Minecraft 世界叫 `carto_world`。
- bbox 使用转换脚本打印的值。

PowerShell 示例：

```powershell
.\arnis-windows.exe --file arnis_osm.json --bbox "-0.064837946,-0.064408906,0.066602622,0.064405975" --output-dir "C:\Users\<你的用户名>\AppData\Roaming\PrismLauncher\instances\<实例名>\minecraft\saves\carto_world" --ground-level 64 --fillground --land-cover=false --spawn-lat 0.000882338 --spawn-lng -0.000001466
```

参数说明：

- `--file arnis_osm.json`：使用脚本生成的 OSM JSON。
- `--bbox "..."`：使用脚本打印的 `arnis bbox`。
- `--output-dir "..."`：具体 Minecraft 世界目录。
- `--ground-level 64`：把生成内容放在常见地面高度附近。
- `--fillground`：填充地面，避免只有线和建筑悬空或在底部。
- `--land-cover=false`：不下载额外土地覆盖数据，减少联网依赖。
- `--spawn-lat` / `--spawn-lng`：让出生点落在 bbox 中心附近。

如果你的 bbox 不同，可以用这个公式取中心点：

```text
spawn-lat = (min_lat + max_lat) / 2
spawn-lng = (min_lng + max_lng) / 2
```

## 第五步：进入世界查看

Arnis 运行完成后：

1. 打开 Minecraft。
2. 进入 `carto_world`。
3. 如果出生点附近没看到东西，用命令传送到地图中心附近。

以上面这个 bbox 为例，生成区域大约在 Minecraft 的正坐标区域，可以试：

```mcfunction
/tp 7160 80 7310
```

如果还是看不到，试低一点：

```mcfunction
/tp 7160 64 7310
```

或者：

```mcfunction
/tp 7160 -55 7310
```

## 常见问题

### 进世界后什么都没有

优先检查这几项：

1. `--output-dir` 是否指向具体世界目录，而不是 `saves` 根目录。
2. 运行 Arnis 时 Minecraft 是否已经完全关闭。
3. 是否进入了正确的世界。
4. 是否传了正确的 `--bbox`。
5. 是否尝试传送到生成区域中心，例如 `/tp 7160 80 7310`。
6. 是否加了 `--ground-level 64 --fillground`。

### `No additional buildings from Overture Maps for this area`

这通常不是错误，只是表示 Arnis 没有从 Overture Maps 找到额外建筑。使用本脚本时，建筑主要来自 `Building_Boundary.json`。

### `Level.dat not found`

说明 Arnis 没找到 Minecraft 世界的 `level.dat`。通常是输出目录写错了。

错误示例：

```text
...\minecraft\saves
```

正确示例：

```text
...\minecraft\saves\carto_world
```

### 生成范围太大

你当前示例 bbox：

```text
-0.064837946,-0.064408906,0.066602622,0.064405975
```

大约会生成一个十几公里宽的区域，Minecraft 里约一万多格。第一次测试建议在 Carto 里导出小一点的区域，确认流程没问题后再导出完整城市。

## 脚本参数

```text
--roads              Carto 导出的路网 GeoJSON，一般是 Network_Centerline.json
--buildings          Carto 导出的建筑 GeoJSON，一般是 Building_Boundary.json
--output             输出给 Arnis 的 OSM JSON 文件
--bbox               可选，格式 min_lat,min_lon,max_lat,max_lon；传入后会把 Carto 坐标缩放到这个范围
--bbox-out           可选，把 Arnis 需要的 bbox 写到文本文件
--coord-scale        可选，不传 --bbox 时使用的坐标缩放
--origin-lat         可选，不传 --bbox 时使用的纬度偏移
--origin-lon         可选，不传 --bbox 时使用的经度偏移
--bbox-padding       可选，给输出 bbox 增加一点边距
--skip-decoration    可选，跳过 Carto 中 Category=Decoration 的建筑
```

## 数据来源和限制

这个转换脚本只把 Carto 的 GeoJSON 包装成 Arnis 能识别的 OSM JSON。它不会自动生成真实 OSM 的完整标签，也不会补齐地形、土地覆盖、树木、公园等数据。

如果需要更像真实城市的地形和自然环境，可以让 Arnis 直接使用真实经纬度区域和联网数据；如果只是想把《Cities: Skylines II》的城市结构搬进 Minecraft，就使用本教程的 `--file arnis_osm.json` 流程。

## 许可证

本项目使用 GNU Affero General Public License v3.0，详见 `LICENSE`。
