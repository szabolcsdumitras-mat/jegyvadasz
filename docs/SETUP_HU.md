# Jegyvadász – telepítési útmutató

Ez az útmutató lépésről lépésre végigvezet a beállításon. Programozói tudás nem kell hozzá, kb. 40 perc. Négy ingyenes fiókra lesz szükséged, és a végén négy „titkos kulcsot” kell bemásolnod a GitHubba.

> Tipp: a kulcsokat gyűjtsd egy jegyzetbe, amíg a 6. lépéshez nem érsz. Senkinek ne küldd el őket.

---

## 1. GitHub-fiók és a program feltöltése

A GitHub ingyenesen futtatja a programot 15 percenként, akkor is, ha a géped ki van kapcsolva.

1. Regisztrálj: <https://github.com/signup>
2. Jobb felül **+** → **New repository**.
3. Név: `jegyvadasz`. Válaszd a **Public** (nyilvános) lehetőséget. → **Create repository**.
   Miért nyilvános? Így a 15 percenkénti futás és az áttekintő weboldal is **korlátlanul ingyenes**. A titkos kulcsaid (6. lépés) ettől még rejtve maradnak: senki nem látja őket, csak a program kódja és az árak láthatók.
4. Az új oldalon kattints az **uploading an existing file** linkre, és húzd be a program összes fájlját és mappáját (a `.github` mappát is!). → **Commit changes**.

## 2. Travelpayouts – az ingyenes áradat

1. Regisztrálj: <https://www.travelpayouts.com/>
2. A programok között keresd meg az **Aviasales** programot, és csatlakozz hozzá (**Join**).
3. Nyisd meg a profilodat → **API token** (vagy *Settings → API*). Másold ki a tokent.
   → Ez lesz a `TRAVELPAYOUTS_TOKEN`.

## 3. SerpApi – a Google Flights-ellenőrzés

1. Regisztrálj az ingyenes csomagra: <https://serpapi.com/users/sign_up>
2. Belépés után a **Dashboard** oldalon látod a **Your Private API Key** mezőt. Másold ki.
   → Ez lesz a `SERPAPI_KEY`.

Az ingyenes csomag havi 250 keresést tartalmaz; a program úgy van beállítva, hogy ezen belül maradjon (napi legfeljebb 8).

## 4. Telegram-bot – ide érkeznek a riasztások

1. A Telegramban keresd meg a **@BotFather** nevű fiókot (kék pipás), és írd neki: `/newbot`
2. Adj nevet a botnak (pl. *Jegyvadász*), majd egy felhasználónevet, ami `bot`-ra végződik (pl. `jegyvadasz_en_bot`).
3. A BotFather küld egy hosszú kódot, pl. `123456789:AAH...`. Másold ki.
   → Ez lesz a `TELEGRAM_BOT_TOKEN`.

## 5. A saját Telegram chat-azonosítód

1. Keresd meg a saját új botodat a Telegramban, nyisd meg, és nyomd meg a **Start** gombot (vagy írj neki bármit, pl. „szia”).
2. Nyisd meg a böngészőben ezt a címet, a saját bot-tokeneddel:
   `https://api.telegram.org/bot<IDE_A_TOKEN>/getUpdates`
3. A megjelenő szövegben keresd meg ezt: `"chat":{"id":` – az utána álló számot másold ki (pl. `512345678`).
   → Ez lesz a `TELEGRAM_CHAT_ID`.

Ha üres a lista (`"result":[]`), írj még egyszer a botnak, és töltsd újra az oldalt.

## 6. A négy kulcs bemásolása a GitHubba

1. A GitHubon nyisd meg a repódat → **Settings** → bal oldalt **Secrets and variables** → **Actions**.
2. **New repository secret** – négyszer, pontosan ezekkel a nevekkel:

| Name | Secret (érték) |
|---|---|
| `TRAVELPAYOUTS_TOKEN` | a 2. lépés tokenje |
| `SERPAPI_KEY` | a 3. lépés kulcsa |
| `TELEGRAM_BOT_TOKEN` | a 4. lépés kódja |
| `TELEGRAM_CHAT_ID` | az 5. lépés száma |

## 7. Az áttekintő weboldal bekapcsolása

1. A repódban: **Settings** → bal oldalt **Pages**.
2. **Build and deployment → Source**: válaszd a **GitHub Actions** lehetőséget.
3. Az oldal címe ez lesz: `https://<felhasználóneved>.github.io/jegyvadasz/`
   Mentsd el a telefonod kezdőképernyőjére: itt bármikor látod Alicante, Valencia és Madrid összes útvonalát, a legolcsóbbak elöl.

## 8. Felugró értesítés a telefonon

- A Telegramban nyisd meg a botod chatjét → fent a nevére koppintva ellenőrizd, hogy az értesítések **nincsenek némítva**.
- A telefon beállításaiban a Telegram értesítései legyenek bekapcsolva (hang + felugró ablak).

## 9. Indítás

1. A repódban nyisd meg az **Actions** fület. Ha kérdezi, engedélyezd a workflow-kat.
2. Bal oldalt **Jegyvadász** → jobb oldalt **Run workflow** → **Run workflow**.
3. Pár percen belül megérkezik a Telegramra:
   *„✅ Elindult a Jegyvadász. Az első 2–3 hétben árakat gyűjt, riasztás csak utána várható.”*

Ezután magától fut **15 percenként**, éjjel-nappal. Semmi más teendőd nincs.

## Mit jelentenek az üzenetek?

- **🔎 GYANÚS ÁR – ellenőrzés folyamatban** – a program talált egy nagyon olcsó közvetlen járatot. Azonnal szól, hogy ne késs le semmit.
- Rá válaszként jön a második üzenet:
  - **✅ Megerősítve – még elérhető** – a Google Flights is ezt az árat mutatja. Érdemes gyorsan foglalni.
  - **❌ Már nem elérhető** – az ár közben megszűnt.
  - **⚠️ Nem ellenőrizhető** – nem sikerült ellenőrizni (pl. elfogyott a napi keret). Nézd meg magad a linken.
- **⚠️ A Jegyvadász … órája nem kap adatot** – valami gond van (pl. lejárt egy kulcs). Nézd meg az Actions fülön a legutóbbi futást.

## Beállítások módosítása

Minden szabály a `config.toml` fájlban van, magyar megjegyzésekkel. A GitHubon nyisd meg a fájlt → ceruza ikon → írd át → **Commit changes**. A következő órától érvényes. Például:

- `pct = 0.50` → `0.60`, ha csak a legalább 60%-os árakról akarsz hallani.
- `min_gap_world_eur = 150` → nagyobb szám = kevesebb, de nagyobb távolsági riasztás.
- Ha egy célállomás a reptér kódjával jelenik meg (nem városnévvel), írd be a `data/airports.csv` fájlba (kód, ország, városnév).

## Jó tudni

- Az első 2–3 hétben nem jön riasztás: ennyi idő kell, hogy a program megtanulja, mi a „szokásos ár” egy útvonalon.
- Az összegyűjtött árak a GitHub tárhelyén (cache) maradnak meg. Ha a GitHub egyszer törölné, a program elölről kezdi a tanulást.
- Csak közvetlen (átszállás nélküli) járatokat figyel:
  - **Alicante** és **Valencia**: minden nemzetközi járat (Európa és világ), belföld nélkül.
  - **Madrid**: csak az 5 óránál hosszabb járatok.
- Ha egyszerre több olcsó jegy jön, a Google-ellenőrzés sorrendje: Alicante, Valencia, Madrid.
- Az áttekintő oldalon a „~” jel azt jelenti, hogy a szokásos ár az útvonal összes hónapjából számolt (még kevés az adat az adott hónapra); a „még tanul” sorokhoz még nincs elég adat.
