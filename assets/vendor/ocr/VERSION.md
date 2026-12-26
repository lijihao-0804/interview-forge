# 本地 OCR 依赖

保留以下离线发行文件以及许可和声明。识别时只读取本目录中一个 JS 和三个 gzip 文件，合计 4,873,048 字节。脚本入口、选区处理和 Worker 生命周期由 [coach-ocr.js](../../coach-ocr.js) 管理。

## 来源与许可

- [tesseract.js-core 6.1.2](https://registry.npmjs.org/tesseract.js-core/-/tesseract.js-core-6.1.2.tgz) 的 SIMD LSTM 构建，源提交 [3d12e9b2](https://github.com/naptha/tesseract.js-core/tree/3d12e9b2d4e0e9e64bd0793e2c55b2d8f6404884)。Apache-2.0，原包 `package/LICENSE` 见 [LICENSE-core](LICENSE-core)。从包内只提取这份许可、`package/tesseract-core-simd-lstm.js` 及同名的 `.wasm`。
- [Tesseract tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0) 中的简体中文和英文权重。Apache-2.0，原仓 `LICENSE` 见 [LICENSE-data](LICENSE-data)。原始 Git 树为 `65727574dfcd264acbb0c3e07860e4e9e9b22185`。
- WebAssembly 所用依赖的上游声明和来源见 [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt)。This software is based in part on the work of the Independent JPEG Group.

## 复核与重建

获取时已验证 [npm 元数据](https://registry.npmjs.org/tesseract.js-core/6.1.2) 中的 ECDSA 签名和压缩包 SRI。签名公钥 ID 为 `SHA256:DhQ8wR5APBvFHLF/+Tc+AYvPOdTpcIDqOhxsBHRwC7U`。

```text
sha512-pv4GjmramjdObhDyR1q85Td8X60Puu/lGQn7Kw2id05LLgHhAcWgnz6xSdMCSxBMWjQDmMyDXPTC2aqADdpiow==
```

按官方 4.1.0 标签在仓库根目录取原始文件，核对 Git blob ID。

```text
388bac276d033d06e5ed5ba7a7ad14ae58f97dab  chi_sim.traineddata
bbef4675053b5b468cdb477053e28b1c698ba08e  eng.traineddata
d645695673349e3947e8e5ae42332d0ac3164cd7  LICENSE
```

原始 WASM 和两份权重均仅做无损压缩，采用 CPython 3.11.2、zlib 1.2.13 的 `gzip.compress(raw, compresslevel=9, mtime=0)`。JS 与许可保留原文本。更新版本时同步核对入口脚本中的路径、版本、长度和摘要。Worker 在初始化前核对解压后的长度及 SHA-256。

### 未压缩 SHA-256

```text
187d76742dfc0d8929f0b49a619f145bb6370730776c7bd0d3e20c6b2098808d  tesseract-core-simd-lstm.wasm
a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730  chi_sim.traineddata
7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  eng.traineddata
```

### 发行文件 SHA-256

文本以原始 LF 换行核对。

```text
be3504705d7111d1d1f3f7f9dff326c26d334031ede36e31c4d3cf883027e982  tesseract-core-simd-lstm.js
6fdb8efc5e078c73989bd3f0b5a44ca125c00acbfb66f9e1967d111d21c1b6ba  tesseract-core-simd-lstm.wasm.gz
ed85cc1662e3b47492c22a63e9e7e71bdbc67d638a0a783520244b2d7fa7e15a  chi_sim.traineddata.gz
f22e6d9b2804c62b69c5d2afd9007724469ded1c523f939be743bf829fcf9c6d  eng.traineddata.gz
c6596eb7be8581c18be736c846fb9173b69eccf6ef94c5135893ec56bd92ba08  LICENSE-core
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  LICENSE-data
624fdc2110a448d1cd7655f14cbe2034e420283a6afbffcd8e106581be2c6d2f  THIRD-PARTY-NOTICES.txt
```

## 静态服务

入口和 Worker 共用 `/assets/coach-ocr.js?v=1`。同源提供上述 JS 和三个 `.gz` 即可，JS 使用 JavaScript MIME，压缩文件可用 `application/gzip`。浏览器需要安全上下文、Worker、WebAssembly SIMD、Web Crypto 和 DecompressionStream。CSP 需允许同源脚本、Worker、读取静态文件和 WebAssembly 编译。支持将静态文件随站点离线分发，识别期间只在 Worker 内存中处理像素和文本。未引入 CDN、识别历史、持久化字库或外部服务。
