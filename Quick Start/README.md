# Keiko Linux Lab — Quick Start 1.0.2

A magyar nyelvű, interaktív **telepítés utáni varázsló** a Keiko Linux Lab
gyűjteményhez. Friss Arch Linuxot vagy EndeavourOS-t készít elő egy
kiválasztott Keiko asztali profilhoz. Nem telepít operációs rendszert,
nem particionál, nem formáz, és nem írja át a bootloadert.

## Indítás friss rendszeren

Feltételek: már elindult az Arch/EndeavourOS, működik az internet, a helyi
felhasználói fiók, a Git, a Pacman és a sudo. A helyi terminálban normál
felhasználóként dolgozz, ne rootként. Ha nincs sudo, a varázsló kiírja a
rendszergazdai előkészítéshez szükséges lépést (sudo telepítése és visudo).
Ha még nincs Python, az indítószkript jóváhagyás után egy teljes Pacman
tranzakcióval telepíti a Pythont.

A GitHub repó klónozása után:

```bash
cd ~/Projektek/keiko-linux-lab
cd "Quick Start"
./install.sh
```

A klón bárhol lehet; a fenti útvonal csak példa. A program automatikusan
keresi a repó többi alkönyvtárát saját helyéhez viszonyítva. Ha az
indítószkript nem futtatható: `bash install.sh`. A klónnak a teljes,
commitolt forrásfát kell tartalmaznia.

A varázsló minden opciót felkínál, összefoglalja a teljes csomagtervet,
majd jóváhagyást kér. A csomagkezelő normál kérdéseit nem kapcsolja ki.

| Kapcsoló | Mit csinál? |
| --- | --- |
| nincs | Új interaktív terv vagy az utolsó megszakított terv folytatása |
| `--dry-run` | Írásmentes, interaktív terv. Nem telepít Pythont sem, ezért a tervhez már kell Python 3.10+ |
| `--resume` | Az utolsó félbemaradt terv folytatása |
| `--retry-skipped` | Kihagyott, blokkolt vagy elhalasztott lépések újrapróbálása; opcionálisan korábban nem választott alkalmazások és AUR-csomagok hozzáadása |
| `--new` | Új terv a korábbi állapot és naplók megtartásával |
| `--help` | Rövid terminálos súgó |

## Mi történik?

1. A bootstrap előkészíti a Pythont, ha szükséges.
2. Azonosítja az Arch/EndeavourOS rendszert, megjeleníti a processzor,
   kernel és PCI GPU-vendor adatait.
3. Választasz egyetlen asztali környezetet:
   - **i3:** a kanonikus [EndeavourOS/i3 profil](../distros/endeavouros/),
     a [Keiko Installer 1.2](../installers/keiko-endeavouros/) desktop
     üzemmódjával. A saját i3 konfiguráció fixált helyi adatoktól mentes.
   - **bspwm:** [bspwm + Polybar](../dotfiles/bspwm/).
   - **Hyprland:** [Hyprland + Waybar](../dotfiles/hyprland/).
     A repo aktuális Lua profiljához Hyprland 0.55+ szükséges;
     a korábbi konfiguráció csak a dokumentált kompatibilitási tartományhoz való.
   - **XFCE:** a disztribúció asztali környezete, hozzá a
     [Keiko Conky és Fastfetch](../dotfiles/xfce4/) profil. Nem teljes egyedi
     XFCE panel- vagy munkamenet-konfiguráció.
4. Kiválaszthatod a CPU mikroprogramot, a GPU támogatást, a hangrendszert,
   a grafikus belépést (LightDM vagy SDDM), a mindennapi programokat és
   az opcionális alkalmazásokat.
5. Először teljes rendszerfrissítést és alapcsomag-telepítést végez
   (Python, Git, base-devel, pciutils). Ez a biztonságos továbblépés
   feltétele, ezért hiba esetén nem hagyható ki.
6. A [kanonikus csomaglisták](../scripts/installation/packages/) és a
   választott asztali profil alapján **elsőként a vizuális és munkamenethez
   szükséges csomagokat** telepíti: ablakkezelő, panel, ikonok, betűk,
   terminál, fájlkezelő, szükség szerint grafikus belépés, hang, firmware.
   A Font Awesome OTF változatot használja, nem a webes WOFF2 csomagot.
   Minden natív tranzakció teljes rendszerfrissítés (`pacman -Syu --needed`),
   utólagos függőségellenőrzéssel (`pacman -T`, amely ismeri a
   helyettesítő csomagokat). Az OTF betű konkrét csomagját külön ellenőrzi.
7. Mentéssel védve telepíti az asztali dotfile-okat; az eltérő fájlokat
   megtarthatod vagy mentés után lecserélheted.
8. Az **Asztali környezet frissítése** lépés még az alkalmazások előtt
   megkísérli aktiválni a konfigurációt a jelenlegi, megfelelő munkamenetben:
   - i3: konfigurációellenőrzés (`i3 -C`), `i3-msg reload`,
     az aktív konfiguráció elérési útjának ellenőrzése. Rendszerkonfig
     esetén külön jóváhagyással megpróbálható az i3 helyben újraindítása
     (az elrendezés változhat).
   - bspwm: a konfiguráció shell-szintaktikai ellenőrzése és kézi módú
     újrafuttatása, a munkaterületek törlése nélkül. A Keiko Polybar
     saját újratöltését használja; ha nem fut, indítása külön jóváhagyható.
   - Hyprland: `hyprctl reload` és elérhető konfigurációs hibák ellenőrzése;
     a még nem futó Waybar külön jóváhagyással indítható.
   - XFCE: panel és asztal frissítése; a profil Conky/Fastfetch
     kiegészítés, nem egy teljes új XFCE téma. A még nem futó Conky
     i3 és XFCE alatt külön jóváhagyással indítható.
   Ha nincs egyező, aktív grafikus munkamenet, a lépés **elhalasztott**
   lesz, nem hiba. Nem indítunk másik grafikus környezetet, nem
   jelentkeztetünk ki és nem indítjuk újra a gépet. Ha a futó ablakkezelő
   máshonnan olvassa a konfigurációt, a következő bejelentkezés szükséges
   lehet. A háttérképet csak a profil helyi beállításai módosíthatják.
9. Engedélyezi a választott grafikus belépés-kezelőt; nem cserél
   erőltetve másikat és nem indítja el automatikusan.
10. Az AMD és NVIDIA driverhez a repó meglévő segédszkriptjét használja,
    külön előnézettel és kompatibilitási jóváhagyással. A firmware és
    driver nem helyettesíti a generáció/kernel kompatibilitás vizsgálatát.
11. Külön telepítési lépésként telepíti a mindennapi alkalmazásokat,
    telefonos eszközöket, az Echo VLC és Endeavour Care natív csomagjait.
    Ezután a kiválasztott Python Essentials, Echo VLC és Endeavour Care
    saját telepítőit/ellenőrzéseit futtatja. A Python Essentials izolált
    környezetben dolgozik, a Playwright Chromium külön választható.
12. Ha szükséges, a repó forrásellenőrző segédjével telepíti a yay-t
    (az **ELLENORIZTEM** jóváhagyás után). A többi AUR alkalmazást —
    Cisco Secure Client, VMware Horizon Client, madbfs-bin — már a yay
    interaktív függőségfeloldásával telepíti, külön-külön. A yay diff
    és szerkesztési menüjében minden AUR célcsomagot és függőséget
    ellenőrizz (All/A). Nincs `--noconfirm`, nincs automatikus
    ismeretlen forrásjóváhagyás; a build normál felhasználóként fut.
    Ha a yay hiányzik, az attól függő lépések nem futnak le felügyelet nélkül.
13. Opcionálisan engedélyezi a TRIM időzítőt és létrehozza/ütemezi
    a privát rendszerleltárt. A repót tartsd stabil útvonalon.
14. Diagnosztikai ellenőrzés és összesítés: sikeres, kihagyott,
    függőség miatt blokkolt, aktiválásra váró és még függőben lévő
    lépések, a megmaradt hibák és a mentett napló elérési útja.

A naprakész Arch-csomagadatbázis, megfelelő tükrök, hely és internet
feltételek. Teljes frissítés előtt ellenőrizd az [Arch híreit](https://archlinux.org/news/).
Ha csomag hiányzik, a program nem hagyja el észrevétlenül.
A hiba menüjében újrapróbálhatod, javíthatod vagy a nem kritikus lépést
kihagyhatod. A csomaglisták idővel változhatnak; a teljes Arch-tároló és AUR
aktuális elérhetőségét az éles telepítés ellenőrzi, nem a dry-run.

## Folytatás, naplózás, mentés

A telepítés állapota és parancsnaplója saját, 700-as jogosultságú
könyvtárban található:

```text
~/.local/state/keiko-quick-start/
  run-.../
    state.json
    run.log
    desktop-backup-.../
    aur-.../
```

Az XDG_STATE_HOME beállítása esetén azt használja. Az egyes lépések
sikeres befejezésekor atomikusan frissül a mentett állapot. A parancsok
és kilépési kódjuk kerülnek a naplóba; a teljes Pacman műveleti napló
továbbra is a /var/log/pacman.log fájlban található, a terminálos
kimenet nem kerül külön átirányításra. Jelszót nem tárol.

### Hiba esetén

A lépés hibája után választhatsz:
- újrapróbálás;
- kihagyás és folytatás (a kritikus rendszerfrissítés kivételével);
- hibanapló megtekintése (a Quick Start parancsai és hibái, Pacman napló vége);
- kézi javítás normál felhasználói Bash parancssorban, majd `exit`;
- megállás és állapot mentése.

A kezdeti varázslóban az opcionális alkalmazások, AUR-csomagok, TRIM és
rendszerleltár esetén háromféle választás van:

- **Most végrehajtjuk** – a lépés bekerül az aktív telepítési tervbe.
- **Később** – a lépés bekerül a tervbe kihagyottként; a program most
  nem hajtja végre, de megjegyzi.
- **Nem kérem ebbe a tervbe** – a lépés nem lesz része a tervnek.

Az asztali profil, grafikus belépés, hang és hardver alapbeállításait
továbbra is az eredeti módon választod ki. A Playwright Chromium a
Python Essentials részét képező külön választás.

A kihagyás valódi kihagyás; nem kerül sikeresként a jelentésbe.
A függő lépések automatikusan blokkolva lesznek (például dotfile
és aktiválás, ha a vizuális csomagok nem települtek; az Echo VLC ellenőrzése,
ha a saját csomagjai hiányoznak). A független feladatok továbbhaladnak.
A hibás lépés részben végrehajtódhatott; ez nem rendszer-visszagörgetés.

A `--resume` a még függőben lévő lépéseket folytatja. A már befejezett
tervhez a `--retry-skipped` a kihagyott, blokkolt vagy másik
munkamenetre halasztott lépéseket veszi elő, eredeti sorrendben.
Emellett külön jóváhagyással felajánlja a tervből korábban kimaradt
opcionális alkalmazásokat, a TRIM/rendszerleltár lépéseket és a
még nem telepített AUR-csomagokat. A már sikeres lépések nem futnak újra.
A kiegészített terv jóváhagyása előtt semmit nem ment; elfogadáskor
megőrzi a korábbi állapot másolatát.
Sikeres újrapróbáláskor ezek kikerülnek a hibás/kihagyott listából.

Az 1.0.1-ben a kezdeti „nem” választások nem kerültek a mentett tervbe.
Az 1.0.2 képes ezeket a korábban nem választott opcionális lépéseket
a már befejezett 1.0.1-es tervhez hozzáadni. A régi állapot törlése vagy
`--new` nem szükséges. A konkrét korábbi szándékot (későbbre halasztás
vagy végleges elutasítás) nem lehet utólag kitalálni, ezért külön dönthetsz.
Ha egy újrapróbálást félbeszakítasz, a megkezdett lépés ismét függőben van.

### Folytatás frissített forrásból

A nyomon követett repófájloknak továbbra is tiszta, commitolt állapotban
kell lenniük. Ha a commit megváltozott, a varázsló megmutatja a régi
és új azonosítót, lehetőség szerint a Git diff összesítőjét, és külön
jóváhagyást kér (alapértelmezésben nem). A korábbi állapotot elmenti,
majd a mentett tervet folytatja. A már kész lépések nem futnak újra;
ha azok is módosultak és újraellenőrzést szeretnél, használd a `--new`-t.

Az 1.0 állapotfájlokat is felismeri: a közös, korábbi natív csomaglépés
helyett az új csomagcsoportokat újra ellenőrzi, a többi elvégzett lépést
megőrzi és a korábbi választásokat átveszi. Az eredeti állapot megmarad
külön mentésben. Az 1.0.1 új mentéseit az 1.0 nem tudja értelmezni.

A csomagtelepítés a `--needed` használatával nem telepíti újra feleslegesen
a már naprakész csomagokat; a rendszerfrissítés továbbra is lefuthat.

Az i3 mentéseit a meglévő Keiko Installer kezeli
(`~/.local/state/keiko-installer/backups/` alapértelmezésben).
A másik három profil fájljai kifejezett, felülvizsgált útvonallistákból
kerülnek másolásra. A felülírás előtt a Quick Start saját mentést készít,
a szimbolikus linkeket visszautasítja, és a shell/parancsfájlok futtatási
jogát a repó forrásfájljának módjából veszi át. Egyetlen profilhoz sem
másolja át a repóban esetleg jelen lévő, nem manifestált helyi titkokat.

## Mit kell még kézzel elvégezni?

- A sudo és a hálózat működése az alaptelepítés feladata. Nem cserélünk
  aktív hálózati szolgáltatást; nem engedélyezünk SSH-t, autologint vagy
  távoli hozzáférést.
- Ellenőrizd a grafikus munkamenetet, hangot, billentyűzetet, monitort,
  hardverdrivert, mikroprogram/bootloader integrációt és a szolgáltatásokat.
  A választott display manager csak grafikus target indításakor indul.
- Állítsd be a saját háttérképedet, helyi billentyűzetkiosztást,
  a személyes időjárás-API-kulcsot és az opcionális menetrendet.
  Lásd a profilok leírását és az [időjárás útmutatót](../docs/weather-configuration.md).
- XFCE esetében a Conky kézi indítása a `bash ~/.config/conky/start.sh`
  paranccsal lehetséges; tesztelés után add hozzá az autostarthoz.
- A telefonos opció az ADB és scrcpy eszközöket telepíti, nem tartalmaz
  külön Samsung DeX Launcher programot és nem párosít telefont.
- A TF alkalmazásokat, a Nexus programot, a projektfájlokat és az
  adatbázisokat külön kell visszaállítani a saját mentésből. A Python
  Essentials a függőségeket biztosítja; nem telepíti magukat a TF appokat.
- A TF Chromium Arch alatt best-effort, és a PyPI kerekek elérhetősége
  eltérő Python-verzióknál változhat. Ha egy venv elavult, ne másold át
  másik gépről; ellenőrizd a meglévő programok saját README-jét.
- Az AUR munkahelyi VPN programjai külön konfigurációt és esetenként
  licencelt telepítőfájlokat igényelhetnek.

## Ellenőrzés

A repó gyökérkönyvtárában:

```bash
bash -n "Quick Start/install.sh"
python3 -B -m unittest discover -s tests -p test_quick_start.py -q
python3 -B scripts/checks/check_repository.py
```

A tesztek helyi fixture-ökkel ellenőrzik a csomagválasztást, a hardver
felismerést, a biztonsági mentést, az útvonalvédelmet, a dry-run módot,
a driver delegálást, a csomaghelyettesítést, a kihagyást és függőségi
blokkolást, a mentett állapot migrációját, az AUR és asztali frissítés
parancsait, valamint a megszakított újrapróbálást.
Nem telepítenek csomagot és nem engedélyeznek szolgáltatást.
A tényleges telepítést friss Arch virtuális gépen vagy külön gépen kell
élesben ellenőrizni (csomagtárolók, GPU, i3/Wayland/XFCE munkamenet,
PyPI és AUR).


## 1.0.1 – változások (2026-12-21)

- Font Awesome: `otf-font-awesome` a kivezetett TTF csomag helyett.
- Pacman-alapú függőségi ellenőrzés, lemondott tranzakció felismerése.
- Vizuális csomagok és dotfile-ok előrehozása; egyező aktív munkamenet frissítése.
- Csoportonkénti alkalmazástelepítés és yay alapú AUR-függőségfeloldás.
- Hibamenü újrapróbálással, kihagyással, kézi javítással és naplóval.
- `--retry-skipped`, állapotmigráció, jóváhagyott folytatás commitcsere után.
- Új offline regressziós tesztek. Az éles VM-próba továbbra is szükséges.


## 1.0.2 – változások (2026-12-22)

- A kezdeti választásnál megkülönbözteti a „Most”, „Később” és „Nem kérem”
  döntéseket az opcionális alkalmazásoknál és AUR-csomagoknál.
- A későbbre halasztott lépések már az első mentéskor szerepelnek a
  kihagyott listában, és megjelennek a telepítési összesítőben.
- A `--retry-skipped` a befejezett 1.0.1-es tervből kimaradt AUR-csomagokat
  és egyéb választható modulokat is felajánlja, a sikeres lépések ismétlése nélkül.
- Az eredeti állapot megőrzése és külön jóváhagyás tervbővítéskor.
- Új regressziós teszt a 15 sikeres lépésből álló virtuális gépes esethez.
