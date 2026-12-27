# Hexstride Guard

Oyun sunucularının ürettiği sayısal oturum özetlerini değerlendiren yerel anomali servisi. Her profil ayrı bir Isolation Forest modeli kullanır. İstemciyi taramaz. Otomatik ceza uygulamaz.

## Windows'ta başlatma

Python 3.11 ile PowerShell içinde proje klasöründen çalıştırın.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe guard.py
```

http://127.0.0.1:8765/docs sayfasında API'yi deneyin. İkinci bir PowerShell penceresinde aynı klasörden örnek gönderin.

```powershell
Invoke-RestMethod http://127.0.0.1:8765/profiles
Invoke-RestMethod http://127.0.0.1:8765/v1/score -Method Post -ContentType application/json -InFile example.json
```

## Kendi sunucunu bağlama

İstekleri güvenilir oyun sunucusundan gönderin. Oyun motoru veya programlama dili fark etmez. Her istekte aynı süre veya aynı tur kapsamındaki tek bir oturum özeti kullanın. Her profilin metriklerini ve birimlerini sabit tutun. Hesap adı yerine rastgele bir oturum kimliği kullanın.

```json
{"profile":"arena.ranked.mouse.v1","session_id":"run-42","metrics":{"accuracy":0.35,"reaction_ms":310,"hit_rate_per_min":12}}
```

Sunucu tarafında fiziksel sınırları ve yeterli örnek sayısını kontrol edin. Servis sayısal biçimi ve alan adlarını doğrular. Her oyunun geçerli değer aralıklarını bilemez.

## Gerçek verilerle model oluşturma

1. demo.py ile oluşan demo_data klasöründeki JSON dosyalarını biçim örneği olarak kullanın. Gerçek verileri ayrı bir baselines klasörüne koyun. Demo komutu demo_data içindeki iki örneğin üzerine yazar.
2. Her oyun, sürüm, mod ve giriş cihazı için uygun bir profile adı seçin. features listesine 2–64 farklı metrik adı yazın. Her satır bu sıradaki değerlerden oluşur.
3. Doğrulanmış normal oturumlardan train için en az 200, calibration için en az 199 ayrı satır sağlayın. Oyuncuları iki grup arasında ayırın. Aynı veriyi tekrarlamayın. Gerçek veride synthetic alanını false yapın.
4. PowerShell'de $env:GUARD_BASELINES = "baselines" ayarlayıp guard.py dosyasını yeniden başlatın. Model açılışta eğitilir. Servis oturumları saklamaz ve gelen isteklerden öğrenmez.
5. Ayrı, etiketli bir test kümesinde yanlış alarm ve kaçırma oranlarını oyun, beceri seviyesi ve gecikmeye göre ölçün. Sürüm değişimlerinde yeniden değerlendirin.

## Sonuçları yorumlama

- tail_p, kalibrasyon grubunda en az bu kadar sıra dışı puanların düzeltilmiş kuyruk oranıdır. Hile olasılığı değildir.
- review, tail_p en fazla 0.01 olduğunda insan incelemesi önerir. no_flag yalnızca eşik aşılmadığını gösterir.
- unusual_metrics, eğitim verisinin yüzde 1–99 aralığı dışında kalan ölçümleri gösterir. Bu liste modelin nedenini kesin olarak açıklamaz.
- Bilinmeyen profil 404, hatalı metrikler 422 döndürür.

Sentetik örnekler doğruluk ölçümü sağlamaz. Yüksek beceri, gecikme veya hatalı telemetri de sıra dışı sonuç verebilir. Servis yalnızca localhost üzerinde çalışır. Kimlik doğrulama ve istek sınırları eklenmeden internete açmayın.

## Doğrulanmış maçlarla yeniden eğitim

Model maç sırasında değişmez. Oyun sunucusunda kaydedilen oturumları ayrı bir inceleme sürecinden geçirin. Sadece normal olduğu doğrulanan, eğitim ve kalibrasyonda kullanılmamış maçları reviews.jsonl içine her satırda bir JSON nesnesi olacak şekilde yazın. no_flag sonucu tek başına onay sayılmaz. Oyunculardan doğrudan onay dosyası kabul etmeyin.

Aşağıdaki örnek yalnızca sentetik denemedir.

```powershell
'{"profile":"arena.ranked.mouse.v1","session_id":"new-001","metrics":{"accuracy":0.37,"reaction_ms":315,"hit_rate_per_min":13},"verdict":"verified_normal"}' | Set-Content -Encoding utf8 reviews.jsonl
.\.venv\Scripts\python.exe retrain.py demo_data/arena.ranked.mouse.v1.json reviews.jsonl candidate/arena.ranked.mouse.v1.json
```

Komut yeni eğitim satırlarını ekler, kalibrasyon kümesini sabit tutar ve modelin eğitilebildiğini kontrol eder. Yeni dosya aday veri kümesidir. Mevcut dosyaları değiştirmez. Önceki inceleme kimliklerini tekrar kabul etmez. İlk veri kümesinin kimlikleri bulunmadığından ilk kayıtların tekrarlanmadığını siz kontrol edin.

Yeni sürümü bağımsız bir test kümesinde önceki sürümle karşılaştırın. Diğer profilleri de aday dizinine kopyalayın. Sonuç uygunsa GUARD_BASELINES ortam değişkenini bu dizine yöneltip servisi yeniden başlatın. Sonraki güncellemede son onaylanan dosyayı kaynak, yeni bir dizini hedef olarak kullanın. Geri almak için önceki dizini seçip yeniden başlatın. Gerçek oyuncu verilerini GitHub'a yüklemeyin.
