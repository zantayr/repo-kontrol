# TrapCheck

**Kurmadan önce tuzağı fark et.** Bir GitHub reposunu, yapay zekâ skill'ini veya MCP sunucusunu önce kontrol eder.

[English](README.md)

Artık birçok kişi bir videoda gördüğü linkten yapay zekâ aracı kuruyor. Bu repoların bazıları sahte kopya, bazıları da kurulum sırasında bilgisayarda komut çalıştırıyor. Bu araç repoyu önce okur ve neye bakman gerektiğini söyler.

Bu bir ön kontroldür; **antivirüs değildir, garanti vermez**.

## Sonuçlar

| Sonuç | Anlamı |
|---|---|
| 🟢 `TEMİZ GÖRÜNÜYOR` | Bilinen tehlikeli bir kalıp bulunmadı |
| 🟡 `DİKKAT` | Karar vermeden önce bulguları oku |
| 🔴 `KURMA` | Ciddi bir kalıp bulundu |

Her bulguda dosya, satır ve kısa bir açıklama yer alır.

## Kullanım

Python 3.8 veya üstü yeterli, başka kurulum gerekmez.

```
python tara.py sahip/repo
python tara.py https://github.com/sahip/repo
python tara.py klasor/yolu
```

Ayrıntılı çıktı için `--json` ekle. GitHub anonim kullanımda saatte 60 isteğe izin verir; daha fazlası için `GITHUB_TOKEN` tanımla.

## Neye bakar?

- **Kaynak:** reponun ve hesabın yaşı, olağan dışı yıldız artışı, kopya olup olmadığı, aynı adlı daha popüler repolar
- **Tehlikeli kalıplar:** indirilip doğrudan çalıştırılan betikler, SSH anahtarına veya tarayıcı şifrelerine erişim, dışarı veri gönderme, Windows Defender'ı kapatma
- **Yapay zekâya gizli talimat:** Markdown dosyalarında, asistanı kullanıcıdan habersiz yönlendiren metinler
- **Kendiliğinden çalışanlar:** npm kurulum betikleri, `setup.py`, Claude Code kancaları, MCP başlatma komutları
- **Bağımlılıklar:** [OSV.dev](https://osv.dev) kaydındaki zararlı veya açıklı paketler
- **Sahte indirme sayfaları:** şifreli arşivler ve saklanmış indirme linkleri

Repoyu zip olarak indirir ve metin olarak okur. **Taradığı kodu çalıştırmaz.** Bilgisayarda SkillSpector veya ClamAV kuruluysa indirilen dosyaları onlara da taratır.

## Claude Code'da kapı olarak kullanma (isteğe bağlı)

`hook.py`, `git clone` gibi komutlardan önce taramayı çalıştırır: `KURMA` çıkarsa engeller, `DİKKAT` çıkarsa sorar, bir şey bulmazsa karışmaz. Ayar örneği [İngilizce sayfada](README.md#use-it-as-a-gate-in-claude-code-optional).

## Sınırlar

- Bilinen kalıpları arar; yeni bir saldırı türünü kaçırabilir.
- Yalnızca ana dalı okur. Release dosyalarını, çok büyük dosyaları ve `dist`, `build`, `node_modules` klasörlerini okumaz.
- Kapı yalnızca GitHub adreslerini görür; sıradan bir `pip install paket` komutunu kontrol etmez.
- Güvenlik araçlarında yanlış alarm verebilir, çünkü onlar saldırı kalıplarını metin olarak içerir. **Bu repo da kendini tarayınca aynı nedenle `KURMA` alır.**

## Ne öğrendim?

Eski bir sürüm iki sahte repoya "temiz görünüyor" dedi. Kod zararsızdı; tuzak README'deydi ve GitHub dışındaki şifreli bir indirmeye yönlendiriyordu. Bunun için bir kural ve aynı hata geri gelmesin diye bir test ekledim.

Zor olan tehlikeli kalıbı bulmak değil, yanlış alarmı azaltırken gerçek sorunun aynı istisnanın arkasına saklanmasını önlemekti.

## Testler

```
python -m unittest discover -s tests
```

İnternet gerekmez. Şüpheli örnekler geçici klasöre yazılır, metin olarak taranır ve silinir; hiç çalıştırılmaz.

## Hakkında

Aracın neyi kontrol edeceğine ve ne zaman uyaracağına ben karar verdim. Kod bir yapay zekâ asistanıyla (Claude) yazıldı.

Mehmet Akif Kara · [LinkedIn](https://www.linkedin.com/in/mehmet-akif-kara)
