# 做角色（人、動物）

**繁體中文** · [English](en/characters.md)

新增模型時勾「這是角色」，選風格，再按「照角色常用的勾步驟」。三種風格的做法不一樣。下面是請 AI 做的時候；也可以用現成的或自己做，看需求選。

| 風格 | 身體怎麼來 | 要不要另外安裝 |
|---|---|---|
| 低面數單色、手繪卡通 | AI 可以寫腳本從頭做 | 不用 |
| 寫實 | 用 MPFB 外掛照你的設定產生，AI 再整理成遊戲用的大小、綁骨架、做動作 | 要，見下面 |

## 寫實的人：安裝一次

用到兩樣別人做的東西，都是免費的，工具沒有把它們放進來，要自己裝：

| 東西 | 用途 | 授權 |
|---|---|---|
| [MPFB](https://static.makehumancommunity.org/mpfb.html)（MakeHuman 的 Blender 外掛） | 產生人體 | 程式 GPL-3；它產生的人是 CC0，可以放進自己的遊戲 |
| [MakeHuman system assets](https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html)（素材包，約 270 MB） | 頭髮、衣服、皮膚、眼睛 | CC0 |

1. 打開 Blender（要跟 `BLENDER` 指的是同一個），Edit > Preferences > Get Extensions，搜尋 MPFB，按 Install。
2. 從上面的連結下載素材包的 zip，不用解壓縮。
3. 在 3D 畫面按 N 打開右邊的面板，選 MPFB 分頁，在 Apply assets > Library Settings 按 Load pack from zip file，選剛才的檔案。裝的時候 Blender 會停住一下，裝完重新開 Blender。
4. 執行 `python orchestrator.py person --list`（或在模型頁按「列出可以選的頭髮、衣服、皮膚」），列得出名稱就是裝好了。

素材包請用官方的新版。很舊的版本標的是 AGPL，不是 CC0，工具會提醒你。其他的素材包有些是 CC-BY（名稱有 02、03 的多半是，見[素材包清單](https://static.makehumancommunity.org/assets/assetpacks/index.html)），要標示作者；工具會把查得到的授權寫進 `SOURCES.md`，查不到的要你自己填。MPFB 的資料夾要用預設的位置，改到別處時工具找不到素材。

## 寫實的人：每次怎麼做

1. 新增模型：勾「這是角色」，風格選寫實，按「照角色常用的勾步驟」（高模會選「現成素材」）。
2. 在模型頁改 `person.json 人物設定`，存檔：

   | 項目 | 寫什麼 |
   |---|---|
   | `gender` | `male` 或 `female` |
   | `age` | 18 到 90（素材的衣服是大人的尺寸） |
   | `height` | 身高，公尺，1.4 到 2.1（鞋底到頭頂，不含頭髮） |
   | `muscle`、`weight` | 0 到 1，0.5 是普通 |
   | `race` | 臉型的比例，例如 `{"asian": 1}`，可以混合 `asian`、`caucasian`、`african` |
   | `skin`、`hair`、`eyebrows`、`eyelashes`、`eye_color` | 素材的名稱；除了 `skin`，不要的寫 `null` |
   | `clothes` | 衣服和鞋子的名稱，至少一件 |

3. 按「產生人物」，或執行 `python orchestrator.py person <模型名稱>`。不用 AI，大約十秒到一分鐘。會做好 `inputs/high.blend`，並填好來源和授權；spec.json 的大小還沒填時也會照量到的填。原本的高模搬到 `inputs/_old/`。
4. 用 Blender 打開 `inputs/high.blend` 看看，不滿意就改設定再按一次。你也可以在 Blender 裡自己改，存檔就好。
5. 填好 spec.md（要哪些動作、長什麼樣子），再讓 AI 做。

圖片縮到 2048，整個人大約 2 萬多個三角形，適合主角；一次出現很多人的遊戲，請把 spec.json 的 `max_triangles`、`max_texture` 調低。

## 試過的方法

| 方法 | 結果 |
|---|---|
| 低面數：6 到 8 邊的管子拼成人 | 可以。約 1200 個三角形，外形和動作都通過關卡 |
| 卡通：管子加橢圓球，五官分層疊，頭髮用一束一束的 | 可以。約 13000 個三角形，外形和動作都通過關卡 |
| 寫實：AI 從頭捏身體和臉 | **不行**。6 萬個三角形還是像假人模特兒，臉、嘴唇、脖子都不自然，也沒有皮膚的貼圖 |
| 寫實：MPFB 產生，減面後重新接材質，用素材原本的權重 | 可以。約 2 萬個三角形；換性別、身高、頭髮、衣服，同一份建模和動作的腳本不用改也通過關卡 |
| 衣服換色用座標判斷 | 不行，邊緣是鋸齒。改用「第幾圈」決定顏色 |
| 分部位的身體用自動權重 | 沒有採用。照名稱指定骨頭，關節附近慢慢換手，結果固定，也不會刷到別的部位 |
| 用整個模型的方向轉手腕 | 不行，手肘是彎的，手會甩到肚子前面。改成繞著骨頭自己的長度轉 |

還做得不夠好的地方：寫實的髮際線太整齊、有小鋸齒，眼睛比較沒有神；卡通只用單色，沒有畫上去的花紋；低面數的臉很簡單。動物還沒有試過。
