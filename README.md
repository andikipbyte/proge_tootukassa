# Tööotsingu abiline

**Autorid** Andi Kipper, Jaanus Juhanson ja Gregor Erik Konsa

Eestikeelne Pythoni programm otsib Eesti Töötukassa avalikke tööpakkumisi. Tulemuses on ametinimetus, tööandja, asukoht, avaldatud palgasumma ja link kuulutusele.

## Graafiline rakendus

Vaja on Python 3.10 või uuemat koos Tkinteriga ning internetiühendust Töötukassa päringuteks.

```sh
python -m pip install -r requirements.txt
python gui.py
```

Thonnys paigalda `pypdf` menüüst **Tools → Manage packages** (versioon `7.3.1`), ava `gui.py` ja vajuta **F5**. Hoia projekti Pythoni failid samas kaustas.

- **Vali CV** avab tekstiga PDF-i või Wordi `.docx` faili. Rakendus pakub ametinimetuste ja oskuste vastete järgi üht tööpakkumist ning selgitab valikut. CV sisu ja faili asukoht jäävad arvutisse.
- **Sobib** avab pakkumise andmed. **Kandideeri Töötukassas** avab originaalkuulutuse brauseris.
- **Ei sobi** avab unistuste ameti välja. Sama otsingu saab avada nupuga **Otsi ametit ilma CV-ta**. Sisesta amet ja vajuta **Enter**.

Loetamatu, skannitud või parooliga kaitstud PDF-i korral vali tekstiga PDF või Wordi CV. Võid jätkata ka ametiotsinguga. PDF võib olla kuni 25 lehekülge pikk ja CV fail kuni 10 MB.

## Käsurida

Käsureaversioon kasutab Pythoni standardteeki.

```sh
python main.py
python main.py --keyword "puhastusteenindaja"
python main.py --all
python main.py --all --limit 10
```

Argumentideta käivitamisel küsib programm märksõna. Tühja sisendi korral laadib see kõik Töötukassa avaliku otsingu tulemused. Kõigi kuulutuste ja nende avaliku palgainfo laadimine võib võtta mõne minuti. Piiratud otsingu statistika käib kuvatud kuulutuste kohta.

Esialgne käsurea näide on failis `tootukassa_working.py`.

## Andmed ja palgastatistika

[Töötukassa avalik tööpakkumiste otsing](https://www.tootukassa.ee/et/toopakkumised) kasutab GraphQL-liidest. Programm loeb selle JSON-vastuseid lehekülgede kaupa ja küsib avaldatud palgasummad kuulutuste detailidest. Tulemused pärinevad käivitamise ajal kättesaadavatest kuulutustest.

Kokkuvõte näitab kuvatud pakkumiste arvu ning väikseimat ja suurimat avaldatud palgasummat eurodes. Vahemiku puhul lähevad arvesse mõlemad piirid. Ühe piiri puhul läheb arvesse see avaldatud summa. Pakkumised, millel arvuline palgainfo puudub, lähevad arvesse pakkumiste koguarvus. Summasid kuvatakse nii, nagu need kuulutuses esitati, ja eri töökoormuste summasid ei teisendata.

Veebilehe GraphQL-liides võib muutuda. Ühenduse tõrke või ootamatu vastuse korral kuvab programm eestikeelse veateate.

## Testid

```sh
python -m unittest discover -s tests -v
```

Testid kasutavad näidis-CV-sid ja sünteetilisi Töötukassa vastuseid. Enne kogu testikomplekti käivitamist paigalda `requirements.txt` sõltuvus.
