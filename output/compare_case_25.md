# Perbandingan Max-Flow: case_25_rombongan_besan

| Tahap | Algoritma | Max-Flow | NetworkX | Waktu (ms) | Kerja internal | Cek |
|---|---|---|---|---|---|---|
| Awal | FordFulkerson | 76 | 76 | 0.995 | 3 jalur augmentasi | OK |
| Awal | Dinic | 76 | 76 | 1.515 | 4 fase BFS | OK |
| Awal | PushRelabel | 76 | 76 | 1.865 | 108 push + 88 relabel | OK |
| Event 1 | FordFulkerson | 72 | 72 | 0.895 | 2 jalur augmentasi | OK |
| Event 1 | Dinic | 72 | 72 | 1.142 | 3 fase BFS | OK |
| Event 1 | PushRelabel | 72 | 72 | 3.524 | 233 push + 168 relabel | OK |
| Event 2 | FordFulkerson | 67 | 67 | 0.963 | 2 jalur augmentasi | OK |
| Event 2 | Dinic | 67 | 67 | 1.156 | 3 fase BFS | OK |
| Event 2 | PushRelabel | 67 | 67 | 3.746 | 256 push + 170 relabel | OK |
| Event 3 | FordFulkerson | 5 | 5 | 0.670 | 1 jalur augmentasi | OK |
| Event 3 | Dinic | 5 | 5 | 0.736 | 2 fase BFS | OK |
| Event 3 | PushRelabel | 5 | 5 | 3.103 | 206 push + 142 relabel | OK |
| TOTAL | FordFulkerson |  |  | 3.523 |  |  |
| TOTAL | Dinic |  |  | 4.548 |  |  |
| TOTAL | PushRelabel |  |  | 12.238 |  |  |

Catatan: setiap event memicu INITIALIZATION ulang pada ketiga algoritma, artinya semuanya menghitung ulang dari nol (bukan increment)
