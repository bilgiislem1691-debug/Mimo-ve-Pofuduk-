# YouTube Agent

YouTube videolarını arar, erişilebilen altyazıları alır ve OpenAI ile Türkçe analiz raporu üretir.

## GitHub Secrets

Repository → Settings → Secrets and variables → Actions bölümünde şu iki secret tanımlanmalıdır:

- `YOUTUBE_API_KEY`: Google Cloud Console üzerinden etkinleştirilmiş YouTube Data API v3 anahtarı.
- `OPENAI_API_KEY`: OpenAI API anahtarı.

Anahtarları koda veya workflow dosyasına yazmayın.

## Çalıştırma

Actions → YouTube Agent → Run workflow üzerinden arama ifadesi ve video sayısı girilebilir. Ayrıca workflow her gün UTC 06:00'da otomatik çalışacak şekilde ayarlanmıştır.

## Çıktılar

Raporlar `reports/YYYY-MM-DD/` klasörüne Markdown olarak kaydedilir ve workflow tarafından depoya commit edilir.

## Notlar

- Yalnızca herkese açık YouTube arama sonuçları kullanılır.
- Altyazı bulunmayan videolar için sistem video izlenmiş gibi davranmaz; raporda bu sınırlama belirtilir.
- YouTube API kota ve erişim sınırları geçerlidir.
