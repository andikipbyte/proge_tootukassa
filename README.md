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
- **Ei sobi** viib tagasi märksõnaotsingusse.

### Otsing ja salvestamine

1. Paki ZIP lahti. Ava terminal kaustas, kus asuvad `gui.py` ja `requirements.txt`, ning kasuta ülaltoodud käivituskäske. Windowsis võid käsu `python` asemel kasutada `py`.
2. Sisesta avalehel näiteks **müüja, koka abi, õpetaja** ja vajuta Enter. See käivitab kolm eraldi otsingut. Fraas „koka abi” jääb kokku. Piisab vastest ühele otsingule. Korduvad märksõnad ja tühjad osad jäetakse vahele.
3. Oota kõigi päringute lõppu. Iga kuulutus kuvatakse ID järgi üks kord. Täpsed ametinimetuste vasted tulevad esimesena. Kui päring ebaõnnestub, proovi uuesti või otsi märksõnu ükshaaval.
4. Vali rida, et näha üksikasju. Topeltklõps või Enter avab kuulutuse brauseris. Kandideerimiseks järgi kuulutuse juhiseid.
5. Vajuta **Salvesta CSV**, vali kaust ja kinnita salvestamine. Fail sisaldab kõiki viimase lõpetatud märksõnaotsingu tabeliridu ja kuulutuste linke. Kui muudad teksti, vajuta enne eksporti uuesti Enter.
6. Kui Excel näitab kõike ühes veerus, impordi fail menüüst **Andmed → Tekstist/CSV-st**. Vali UTF-8 ja eraldajaks semikoolon. Valemina tõlgendatavate tekstide ette lisab programm ülakoma.

Nupp **Kasutusjuhend** avab lühijuhendi. CSV eksport on märksõnaotsingu tulemuste vaates. CV soovituse saamiseks kasuta nuppu **Vali CV**.

Loetamatu, skannitud või parooliga kaitstud PDF-i korral vali tekstiga PDF või Wordi CV. Võid jätkata ka ametiotsinguga. PDF võib olla kuni 25 lehekülge pikk ja CV fail kuni 10 MB.

## Käsurida

Käsureaversioon kasutab Pythoni standardteeki.

```sh
python main.py
python main.py --keyword "puhastusteenindaja"
python main.py --all
python main.py --keyword "müüja, koka abi" --limit 20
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


## Kuidas täiendused töötavad?

- `tootukassa.py` funktsioon `split_keywords` jagab teksti komade kohalt. `search_many` käib fraasid tsükliga läbi ning talletab pakkumised sõnastikus, mille võti on kuulutuse ID. Käsureal kehtib piirang kogu tulemusele.
- `gui.py` järjestab tulemused, näitab neid tabelis ja avab salvestusdialoogi. `main.py` kasutab sama mitme fraasi otsingut käsureal.
- `export_csv.py` funktsioon `build_table` moodustab kahemõõtmelise järjendi. Igas reas on amet, tööandja, asukoht, töötasu ja link. Kui tabelis on tulemusi, annab `table[0][2]` esimese pakkumise asukoha. Graafiline tabel näitab iga rea nelja esimest välja. Funktsioon `save_csv` kirjutab faili kõik viis välja.
- `tests/test_multi_csv.py` kontrollib fraaside eraldamist, korduste eemaldamist, järjestust, tulemuste piirangut ja CSV sisu.

## Käsitsi kontrollimine

Proovi otsingut **kokk, KOKK, koka abi**. Kontrolli, et tehakse kaks otsingut. Võrdle CSV andmeridade arvu ekraani pakkumiste arvuga ning ava üks link. Kontrolli ka salvestamise katkestamist ja tühja otsingut. Kasuta CV katseks väljamõeldud andmeid.
