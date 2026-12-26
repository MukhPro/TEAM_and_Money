<div align="center">

<!-- Animated Cyber Wave Banner -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:070a12,50:00f0ff,100:8b5cf6&height=210&section=header&text=SQUAD.GG&fontSize=64&fontColor=ffffff&animation=fadeIn&fontAlignY=38&desc=Squad%20Finder%20%E2%80%A2%20Team%20Chat%20%E2%80%A2%20Token%20Tournament%20Bracket&descAlignY=62&descSize=18" width="100%" alt="SQUAD.GG Banner" />

<!-- Animated Typing SVG -->
<a href="https://github.com/MukhPro/TEAM_and_Money">
  <img src="https://readme-typing-svg.demolab.com?font=Orbitron&weight=700&size=20&duration=3200&pause=900&color=00F0FF&center=true&vCenter=true&width=760&lines=Squad+Finder+(LFG)+%2B+Single-Elimination+Bracket;Token+Iqtisodiyoti+%26+Sayt+Unvonlari+(Askar+%E2%86%92+IMPERATOR);Jonli+Jamoa+Chati+%2B+Anti-So'kinish+Shadow+Filtri;Unikal+Match+Kodi+%26+Anti-Cheat+Screenshot+Himoyasi" alt="Typing Animation" />
</a>

<br/>

![Python](https://img.shields.io/badge/Python-3.12-00F0FF?style=for-the-badge&logo=python&logoColor=070a12)
![Django](https://img.shields.io/badge/Django-6.1.4-10B981?style=for-the-badge&logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF-3.18.3-8B5CF6?style=for-the-badge&logo=django&logoColor=white)
![Jazzmin](https://img.shields.io/badge/Admin-Jazzmin_4.4-F59E0B?style=for-the-badge)
![Status](https://img.shields.io/badge/Tests-12%2F12_Passing-10B981?style=for-the-badge)

</div>

---

## Loyiha haqida

**SQUAD.GG (`TEAM_and_Money`)** — Django, Django REST Framework va zamonaviy gamer/esports uslubidagi HTML/CSS/JS frontenddan iborat **Squad Finder + Jamoa Chati + Token Turnir Bracket** web-ilovasi.

> **Har bir HTML sahifa alohida CSS va JS fayllariga ega** bo'lib, sahifani qayta yuklamasdan (F5 siz) fonda **jonli avto-yangilanadi**.

---

## Asosiy imkoniyatlar

| Bo'lim | Imkoniyatlar |
| :--- | :--- |
| **Auth, Account & Profile** | Register (`Male / Female` jins tanlovi), Login, Logout, Akkaunt yangilash/o'chirish, Parol almashtirish, Profil CRUD va O'yin ranklari (`PlayerGameRank`), takrorlanmas case-insensitive `username` himoyasi |
| **O'yinlar katalogi** | `Roblox`, `PUBG`, `CS2`, `CS 1.6`, `CS:GO`, `Minecraft` (migratsiya bilan avtomatik seed qilinadi) |
| **Squad Finder (LFG)** | `game`, `post_type`, `has_mic`, `rank_requirement`, `is_active` filtrlari, muallif uchun tahrirlash/o'chirish, Telegram havola, har 5 soniyada avto-yangilanish |
| **Jamoalar & Jonli Chat** | Jamoa yaratish, kapitan tomonidan o'yinchini qidirib qo'shish/chiqarish, **Jonli Jamoa Chati** (2.5s auto-sync), alohida xabar o'chirish va chatni tozalash, taqiqlangan so'zlarni `###` qilib **faqat muallifning o'ziga ko'rsatadigan (shadow-filter)** himoya |
| **Token Iqtisodiyoti** | `TokenTransaction` tarixi (o'chirish/tozalash bilan), Superadmin o'ziga va boshqalarga token tashlashi/yechib olishi, tashqi to'lov aloqasi (`https://mukh.onrender.com`) |
| **4 ta Tarif & Sayt Unvoni** | **1 kun** (`5 000 Token` → 🎖️ *Askar*), **1 oy** (`25 000 Token` → ⚔️ *Qo'mondon*), **1 yil** (`1 000 000 Token` → ⭐ *General*), **Bir umr** (`7 000 000 Token` → 👑 *IMPERATOR*). **Superadmin uchun hammasi BEPUL!** Muddat tugasa ham unvon saqlanadi va yuqori tarifda ko'tariladi |
| **Turnir & Bracket** | `Start` bosilganda unikal `start_code` (`SQGG-XXXXXX`) va `Single-Elimination` daraxti (`BYE` slotlar bilan) yaratiladi; **Anti-cheat** (`match_code` + `SHA-256` takroriy screenshot blokirovkasi + e'tiroz/`dispute`); final tugaganda g'olib jamoaning **BARCHA a'zolariga** mukofot tokeni tushadi |

---

## Loyihani ishga tushirish (Do'stingiz va Localhost uchun)

### 1. Repozitoriyni clone qilish
```bash
git clone https://github.com/MukhPro/TEAM_and_Money.git
cd TEAM_and_Money
```

### 2. Virtual muhit va kutubxonalar
**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. `.env` fayl (ixtiyoriy — localhost uchun tayyor standart sozlamalar bor)
```powershell
copy .env.example .env
```

### 4. Migratsiya, Superadmin, Static va Server
```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py collectstatic --noinput
python manage.py runserver 127.0.0.1:8000
```

Brauzerda oching:
- Asosiy sayt: `http://127.0.0.1:8000/`
- Jazzmin Admin: `http://127.0.0.1:8000/admin/`
- REST API: `http://127.0.0.1:8000/api/`

### 5. Testlarni ishga tushirish
```powershell
python manage.py test main -v 2
```

---

## PythonAnywhere'ga deploy qilish

1. Bash console'da:
   ```bash
   git clone https://github.com/MukhPro/TEAM_and_Money.git
   cd TEAM_and_Money
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py collectstatic --noinput
   ```
2. **Web** bo'limida:
   - **Virtualenv:** `/home/<username>/TEAM_and_Money/.venv`
   - **Static files:**
     - `/static/` → `/home/<username>/TEAM_and_Money/staticfiles`
     - `/media/` → `/home/<username>/TEAM_and_Money/media`
   - **Reload** tugmasini bosing.

---

## Asosiy API Endpointlar

### Auth & Account & Profile
- `POST /api/auth/register/` — Ro'yxatdan o'tish (`username`, `password`, `gender`: `male`/`female`, ...)
- `POST /api/auth/login/` — Kirish (DRF Token qaytaradi)
- `POST /api/auth/logout/` — Chiqish
- `GET / PATCH / PUT / DELETE /api/auth/account/` — Akkauntni ko'rish / yangilash / o'chirish
- `POST /api/auth/change-password/` — Parolni almashtirish
- `GET / PATCH / DELETE /api/profile/` — Profilni ko'rish / yangilash / o'chirish
- `POST /api/profile/ranks/`, `DELETE /api/profile/ranks/<id>/` — O'yin ranklari

### Tokens & Passes
- `POST /api/tokens/grant/` — Token berish (**faqat Superadmin**)
- `POST /api/tokens/deduct/` — Token yechib olish (**faqat Superadmin**)
- `GET / DELETE /api/tokens/transactions/`, `DELETE /api/tokens/transactions/<id>/` — Token tarixi
- `GET /api/tournaments/plans/` — 4 ta tarif va unvonlar ro'yxati
- `POST /api/tournaments/buy-pass/` — Token bilan ruxsatnoma sotib olish (`daily`, `monthly`, `yearly`, `lifetime`)

### Games, LFG, Teams, Chat & Tournaments
- `GET /api/games/` — O'yinlar ro'yxati
- `GET / POST /api/lfg/`, `PATCH / DELETE /api/lfg/<id>/` — Squad Finder
- `GET / POST /api/teams/`, `POST /api/teams/<id>/add-member/`, `POST /api/teams/<id>/remove-member/` — Jamoalar
- `GET / POST / DELETE /api/teams/<id>/messages/`, `DELETE /api/teams/<id>/messages/<msg_id>/` — Jamoa chati
- `GET / POST /api/tournaments/`, `POST /api/tournaments/<id>/register/`, `POST /api/tournaments/<id>/approve-registration/`, `POST /api/tournaments/<id>/start/`, `POST /api/tournaments/<id>/generate-bracket/`
- `POST /api/matches/<id>/submit-proof/`, `POST /api/matches/<id>/dispute/`, `POST /api/matches/<id>/result/`

---

<div align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:8b5cf6,50:00f0ff,100:070a12&height=110&section=footer" width="100%" alt="Footer Wave" />
</div>
