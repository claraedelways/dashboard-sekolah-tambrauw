# Dashboard Visualisasi Optimasi Lokasi Sekolah di Kabupaten Tambrauw

## Deskripsi

Dashboard ini merupakan aplikasi visualisasi berbasis web yang dikembangkan untuk mendukung penelitian mengenai pemerataan aksesibilitas dan optimasi lokasi fasilitas pendidikan di Kabupaten Tambrauw, Papua Barat Daya.

Dashboard menyajikan informasi spasial dan hasil analisis terkait persebaran fasilitas pendidikan tingkat Sekolah Dasar (SD) dan Sekolah Menengah Pertama (SMP).

## Tujuan

Dashboard ini bertujuan untuk menyajikan hasil analisis secara interaktif sehingga dapat membantu memahami kondisi persebaran fasilitas pendidikan, tingkat aksesibilitas, serta alternatif lokasi pengembangan fasilitas pendidikan di Kabupaten Tambrauw.

## Metode Analisis

Analisis yang digunakan dalam penelitian ini meliputi:

- Buffer Analysis untuk mengidentifikasi cakupan aksesibilitas fasilitas pendidikan.
- Nearest Neighbor Analysis (NNA) untuk menganalisis pola persebaran sekolah.
- K-Means Clustering untuk mengelompokkan distrik berdasarkan karakteristik fasilitas pendidikan.
- Location-Allocation dengan pendekatan p-Median untuk mengoptimalkan lokasi fasilitas pendidikan.

## Fitur Dashboard

Dashboard menyediakan visualisasi hasil analisis dalam bentuk peta interaktif, grafik, tabel, serta informasi pendukung mengenai persebaran dan aksesibilitas fasilitas pendidikan.

## Struktur Repository

File utama aplikasi adalah `app.py`, sedangkan `requirements.txt` berisi daftar library Python yang dibutuhkan untuk menjalankan aplikasi.

## Instalasi dan Penggunaan

1. Clone repository ini:

   ```bash
   git clone [URL_REPOSITORY]
   ```

2. Masuk ke direktori proyek:

   ```bash
   cd dashboard-sekolah-tambrauw
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Jalankan aplikasi:

   ```bash
   streamlit run app.py
   ```
