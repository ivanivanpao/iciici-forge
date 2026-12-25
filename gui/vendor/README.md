# 別人的程式

| 檔案 | 內容 | 授權 |
|---|---|---|
| `three.js` | [three.js](https://github.com/mrdoob/three.js) 0.187.0，網頁畫 3D 用。只留 3D 地圖用得到的部分，再壓縮成一個檔案，內容沒有改 | MIT，[LICENSE-three.txt](LICENSE-three.txt) |

放在這裡是為了離線也能用。地圖的程式是 [../map3d.js](../map3d.js)，要用 three.js 的哪些東西寫在 [three-entry.mjs](three-entry.mjs)。

換版本或多用到別的東西時，在工具資料夾外面的空資料夾重新打包（需要 Node.js）：

```
npm install three@0.187.0 esbuild@0.25.0
npx esbuild three-entry.mjs --bundle --format=esm --minify --legal-comments=inline --charset=utf8 --outfile=three.js
```

先把 `three-entry.mjs` 複製到那個資料夾，做好的 `three.js` 再放回來。
