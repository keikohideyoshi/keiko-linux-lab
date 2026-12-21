# Keiko Linux Lab — Quick Start 1.0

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
5. A meglévő [telepítési csomaglisták](../scripts/installation/packages/)
   és az asztali profilok listái alapján összeállít egy közös natív
   csomagtranzakciót. Ez teljes rendszerfrissítést is jelent
   (`pacman -Syu --needed`). Nem futtat részleges csomagfrissítést.
6. Az AMD és NVIDIA driverhez a repó megfelelő meglévő
   segédszkriptjét használja, külön előnézettel és kompatibilitási
   jóváhagyással. Intelhez a kiválasztott Mesa/Vulkan csomagokat adja hozzá.
   A firmware és driver kiválasztása nem helyettesíti a tényleges
   típus/generáció és kernel kompatibilitás vizsgálatát. Hibrid rendszer,
   régi NVIDIA, egyedi kernel, Secure Boot és multilib beállítása kézi feladat.
7. Ha kiválasztottad, a repó AUR segédjével egyenként felajánlja a
   yay, Cisco Secure Client, VMware Horizon Client és madbfs-bin
   forrásának letöltését. AUR csomag csak akkor készülhet el és
   települhet, ha a teljes checkoutot külön ellenőrizted és beírtad
   az **ELLENORIZTEM** szót. Csak normál felhasználóként fut a build;
   a csomagkezelő továbbra is kérhet sudo-jelszót.
8. Mentéssel védve telepíti a kiválasztott desktop konfigurációt.
   A végrehajtás előtt megmutatja a változásokat, az eltérő fájlokat
   megtarthatod, vagy mentés után lecserélheted.
9. Engedélyezi a kiválasztott bejelentkezés-kezelőt és opcionális
   fstrim időzítőt. Nem használ erőltetett display-manager cserét.
   Nem indítja el automatikusan az új grafikus környezetet.
10. Opcionálisan telepíti és ellenőrzi a
    [Python Essentials](../Python%20Essentials/),
    [Echo VLC](../apps/echo-vlc/) és [Endeavour Care](../apps/endeavour-care/)
    függőségeit, a saját telepítőikkel. Az Echo VLC saját felhasználói
    menüindítója is elkészül. A Python Essentials izolált környezetben
    dolgozik; a Playwright Chromium külön választható.
11. Opcionálisan létrehozza és ütemezi a privát rendszerleltárt
    a Keiko Installer meglévő `backup.sh` szkriptjével. A repót tartsd
    stabil útvonalon, amíg az időzítő fut.
12. Ellenőrzi a sikertelen systemd egységeket és a Git állapotot;
    a varázsló megadja a lehetséges grafikus indítási módot.

A naprakész Arch-csomagadatbázis, megfelelő tükrök, hely és internet
feltételek. Teljes frissítés előtt ellenőrizd az [Arch híreit](https://archlinux.org/news/).
Ha csomag hiányzik vagy átnevezték, a telepítő megáll, nem hagyja el
észrevétlenül. Ellenőrizd a nevet és a tárolókat, javítsd a listát, majd
commitolt változás után `--new` kapcsolóval kezdd újra.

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

Ha bármelyik lépés hibás vagy megszakítod, az előző, befejezett lépéseket
a következő indítás átugorja. A hibás lépés részben végrehajtódhatott;
ellenőrizd a konkrét hibát. Ez nem rendszer-szintű visszagörgetés.
A legtöbb opcionális lépés külön ki is hagyható folytatáskor,
a kihagyás szerepel a jelentésben. A már elvégzett csomagtelepítés
idempotens módon újrafuttatható, a telepítő nem töröl alkalmazásadatokat.

A folytatáshoz azonos repo elérési út és Git commit szükséges. Ha közben
frissült a forrás, ellenőrizd az új állapotot és válaszd a `--new` módot.
A módosított nyomon követett repófájlokkal a telepítő nem indul el.
A telepítést újraindítás előtt megszakíthatod a csomagfrissítés végén.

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
felismerést, a biztonsági mentést, a szimbolikus linkek elutasítását,
a dry-run módot, a driver delegálást és a folytatási állapotot.
Nem telepítenek csomagot és nem engedélyeznek szolgáltatást.
A tényleges telepítést friss Arch virtuális gépen vagy külön gépen kell
élesben ellenőrizni (csomagtárolók, GPU, i3/Wayland/XFCE munkamenet,
PyPI és AUR).
