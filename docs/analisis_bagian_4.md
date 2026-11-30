# Analisis Bagian 4
: Komparasi & Graf Dinamis (Case 25, Max-Flow)

> Angka berasal dari `python -m scripts.run_compare_maxflow -n 30`

## 1. Skenario gangguan

| Tahap | Gangguan | Edge | Kapasitas baru | Max-Flow |
|---|---|---|---|---|
| Awal | (kondisi normal) | - | - | 76 |
| Event 1 | Konvoi truk sound horeg melambat di sekitar Patung Sapi | 16→17 | 10 | 72 |
| Event 2 | Cekcok dan antrean panjang di Jl. WR Supratman | 17→18 | 5 | 67 |
| Event 3 | Jalur Kasri ditutup total di simpang percabangan (hipotetis) | 9→10 | 0 | 5 |

Event 3 adalah skenario hipotetis (edge tertutup total). Setelah Event 1 dan 2 menurunkan kapasitas
jalur Patung Sapi, menutup jalur Kasri memaksa seluruh arus lewat 9→16→17→18→19 yang bottleneck-nya 5.
Max-Flow turun dari 76 menjadi 5 (sekitar 6,6% dari kapasitas awal).

## 2. Benchmark tiga algoritma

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

Ringkasan hasil terakhir:

| Algoritma | Total waktu 4 tahap (ms) | Kerja awal |
|---|---|---|
| Ford-Fulkerson (BFS) | 0,887 | 3 jalur augmentasi |
| Dinic | 1,464 | 4 fase BFS |
| Push-Relabel | 7,454 | 108 push + 88 relabel |

Catatan metodologi: unit "kerja internal" tiap algoritma berbeda, jadi tidak boleh dijumlahkan atau
dibandingkan sebagai satu angka. Perbandingan yang adil hanya pada Max-Flow dan waktu.

## 3. Analisis kritis: overkill vs optimal

- Pada graf milik kita, yaitu V = 20 dan E = 24, dari topologinya mirip dengan rantai dengan sedikit branching, jadi ford-fulkeson hanya butuh 3 jalur augmentasi untuk mencapai 76

- Ford-Fulkerson paling cepat (0,887 ms) dinic 1.6x lebih lambat, sedangkan push relabel 8x lebih lambat. namun selisih Dinic dan Ford-Fulkerson kecil, kurang dari 1 ms. Selisih sekecil itu bisa berubah-ubah, kita tidak berani bilang salah satunya lebih unggul untuk graf sekecil ini

- Keunggulan teoretis Dinic dan Push-Relabel baru kelihatan kalau graf-nya besar atau padat. Graf kita masih terlalu kecil untuk itu.

- Ketiganya menghasilkan Max-Flow identik dengan pembanding NetworkX di semua tahap, jadi pilihan
  algoritma di sini bukan soal kualitas solusi, hanya soal biaya komputasi.

## 4. Respons terhadap gangguan: hitung ulang dari nol?

- iya, ketiga algoritma hitung ulang dari nol. Setiap kali ada event, handle_dynamic_event memanggil run() lagi, dan di trace muncul INITIALIZATION sekali per event. Ini juga dicek otomatis oleh test_every_event_reinitializes_from_scratch.


## 5. Optimal global, optimal lokal, atau tidak layak?

- Optimal global: Max-Flow bersifat eksak, bukan heuristik. Pada semua tahap hasil FF, Dinic, dan
  Push-Relabel sama dengan NetworkX


## 6. Keterbatasan temuan bagian ini

- event hanya 3 hipotetis, jadi tidak bisa dipakai sebagai bukti kejadian nyata.