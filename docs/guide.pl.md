# Przewodnik dla rodzin

*[In English](guide.md)*

Jak zainstalować NotHomeAlone w Home Assistant, połączyć je, wybrać dom, pokazać dane
rodziny na panelu i użyć ich w automatyzacjach. Przykłady dotyczą zmyślonej rodziny,
Kowalskich.

1. [Zanim zaczniesz](#zanim-zaczniesz)
2. [Zainstaluj](#zainstaluj)
3. [Utwórz token w NotHomeAlone](#utwórz-token-w-nothomealone)
4. [Połącz](#połącz)
5. [Wybierz dom](#wybierz-dom)
6. [Pokaż na panelu](#pokaż-na-panelu)
7. [Automatyzacje do skopiowania](#automatyzacje-do-skopiowania)
8. [Co warto wiedzieć](#co-warto-wiedzieć)
9. [Późniejsze zmiany](#późniejsze-zmiany)

**Aktualizujesz z wersji 1.0.0?** Przejdź do [Wybierz dom](#wybierz-dom). Do tego czasu
nie wiadomo, kto jest w domu.

## Zanim zaczniesz

Potrzebne są:

- **Home Assistant 2026.11.0 lub nowszy.** Wybierz **2026.12.2 lub nowszy**, bo naprawia
  krytyczną lukę w zabezpieczeniach.
- **NotHomeAlone 1.29.0 lub nowsze**, na własnym serwerze, pod adresem, który Home
  Assistant może otworzyć. Aby wiedzieć, kto jest w domu lub w innym miejscu, potrzeba
  **1.31.0 lub nowszego**. Wszystko inne działa i bez tego.
- **Administrator** w jednym i w drugim.
- **Konto GitHub.** Jest darmowe. Home Assistant prosi o nie, zanim zainstaluje coś z
  linku, i używa go, żeby szukać aktualizacji.

## Zainstaluj

1. W Home Assistant otwórz **Ustawienia › Marketplace**. Za pierwszym razem prosi o
   zgodę na to, że wszystko, co tam jest, tworzy społeczność.
2. Naciśnij **Dodaj z linku** i wklej:

   ```text
   https://github.com/przemczan/not-home-alone-home-assistant
   ```

3. Naciśnij **Dodaj**. Jeśli GitHub nie jest jeszcze połączony, Home Assistant pokaże kod
   i stronę GitHuba, na której się go wpisuje. Nigdy nie pyta o hasło do GitHuba.
4. Zainstaluj NotHomeAlone i **uruchom Home Assistant ponownie**. Ikona pojawia się
   dopiero wtedy, a wcześniej nie ma jej w Marketplace.

**Aktualizacje:** Home Assistant szuka nowej wersji przy starcie i co dwa dni, a znalezioną
pokazuje w **Ustawienia › Aktualizacje**. Nie odłączaj GitHuba, bo przestanie szukać. Po
aktualizacji też uruchom Home Assistant ponownie.

## Utwórz token w NotHomeAlone

Token to klucz, którego używa Home Assistant. Nie jest niczyim hasłem.

1. W NotHomeAlone administrator otwiera **Ustawienia › Integracje** i naciska **Połącz
   aplikację**.
2. Nadaj nazwę, na przykład „Home Assistant”. Rodzina widzi ją przy zadaniach i
   powiadomieniach, które stamtąd przychodzą.
3. Wybierz, co wolno połączeniu:

   | Uprawnienie | Co dostaje Home Assistant |
   |---|---|
   | **Kalendarz** | Wspólne wydarzenia rodziny |
   | **Lista zakupów** | Każdą wspólną listę zakupów |
   | **Zadania** | Wspólne zadania do zrobienia i automatyzacje, które zaczynają się od zadań |
   | **Wysyłać powiadomienia** | Automatyzacje mogą powiadamiać domowników |
   | **Tworzyć zadania** | Automatyzacje mogą tworzyć zadania |
   | **Wiedzieć, w których miejscach są domownicy** | Czy domownik jest w każdym z miejsc zaznaczonych przez rodzica. Tylko dla osób, które na to pozwalają, i nigdy, gdzie są poza tym |

   Trzy ostatnie są wyłączone, dopóki ich nie włączysz. Prywatne rzeczy nigdy nie trafiają
   do Home Assistant.
4. Naciśnij **Utwórz token** i nie zamykaj okna: **token widać tylko raz**.

![Okno Połącz aplikację ze wszystkimi uprawnieniami, po angielsku](images/make-a-token.png)

Obrazek pochodzi z wersji 1.29.0, w której ostatnie uprawnienie miało inną nazwę.

**Aby było wiadomo, kto gdzie jest,** w NotHomeAlone potrzebne są jeszcze dwie rzeczy:

- **Rodzic zaznacza miejsca.** W **Lokalizacja › Miejsca** otwórz formularz miejsca, włącz
  **Integracje mogą wiedzieć o tym miejscu** i zapisz. Zaznacz dom i każde inne miejsce,
  które ma być w Home Assistant, na przykład szkołę. Jeśli przed wersją 1.31.0 w
  NotHomeAlone był ustawiony dom, to miejsce jest już zaznaczone.
- **Każdy domownik na to pozwala:** w Lokalizacji, w części **Kto cię widzi**, włącza
  **Udostępniaj integracjom**. Za dziecko, które samo nie decyduje o swojej lokalizacji,
  wybiera rodzic na stronie dziecka. Do tego czasu nikogo nie widać.

Te nazwy obowiązują od NotHomeAlone 1.32.0. W 1.31.0 są to **Połączenia mogą wiedzieć o tym
miejscu** i **Co wiedzą połączenia**.

## Połącz

1. W Home Assistant otwórz **Ustawienia › Urządzenia oraz usługi**, naciśnij **Dodaj
   integrację** i wybierz **NotHomeAlone**.
2. Wklej **adres** i **token** z okna NotHomeAlone i naciśnij **Zatwierdź**.
3. Home Assistant proponuje przypisanie nowych urządzeń do pomieszczeń. Naciśnij **Pomiń
   i zakończ**.

![Formularz z adresem i tokenem, po angielsku](images/connect.png)

Twoja rodzina jest teraz jednym urządzeniem, a każdy domownik i każde zaznaczone miejsce
też. Jeśli zamiast tego pojawi się komunikat, mówi on, co poprawić.

Adresu zaczynającego się od `http://` używaj tylko w domu, bo każdy w sieci mógłby odczytać
token.

## Wybierz dom

NotHomeAlone mówi, w których z waszych miejsc jest każdy domownik. Ty wskazujesz, które z
nich jest domem, w którym działa Home Assistant:

1. Otwórz **Ustawienia › Urządzenia oraz usługi › NotHomeAlone** i naciśnij **Konfiguruj**
   przy swojej rodzinie.
2. Wybierz miejsce i naciśnij **Zatwierdź**. Jeśli zaznaczone jest tylko jedno miejsce,
   jest już wybrane. Jeśli żadne nie jest domem, wybierz **Żadne miejsce**.

Od tej chwili każdy, kto to udostępnia, jest w domu albo poza domem. Bez wybranego domu stan
domowników jest **nieznany**, a nigdy „poza domem”, i automatyzacje związane z domem się nie
uruchamiają. Pozostałe miejsca działają tak samo.

Jeśli czegoś brakuje, mówi o tym **Ustawienia › System › Problemy**:

| Co tam jest | Co zrobić |
|---|---|
| **Zaktualizuj serwer NotHomeAlone** | Zaktualizuj go do 1.31.0 lub nowszego, a potem wybierz dom |
| **Wybierz dom** | Wybierz go jak wyżej |
| **Nie ma już miejsca, które było domem** | Wybierz inne albo poproś rodzica, żeby znów zaznaczył je w NotHomeAlone |

**Po aktualizacji z wersji 1.0.0** panele, osoby i automatyzacje zostają bez zmian. Zaczną
znów działać, gdy serwer będzie zaktualizowany, a dom wybrany.

## Pokaż na panelu

1. Otwórz **Ustawienia › Panele › Dodaj panel › Nowy panel od podstaw**, nazwij go
   „Rodzina” i otwórz.
2. Naciśnij ołówek u góry, a potem **+** w sekcji.
3. W **Według encji** wyszukaj jedną z poniższych, wybierz ją, a potem proponowaną kartę:

   | Wyszukaj | Karta | Pokazuje |
   |---|---|---|
   | **Kalendarz** | Kalendarz | Wydarzenia rodziny |
   | **Zadania do zrobienia** | Lista zadań | Co jest jeszcze do zrobienia, dla kogo i na kiedy |
   | Nazwa listy, na przykład **Spożywcze** | Lista zadań | Co zostało do kupienia |
   | Imię domownika | Kafelek | W domu lub poza domem, dla osoby, która to udostępnia. To samo wyszukiwanie pokazuje ją w każdym miejscu |
   | Nazwa miejsca, na przykład **Szkoła** | Kafelek | Czy domownik tam jest |

4. Zrób to samo dla każdej karty i naciśnij **Gotowe**.

Karta listy zadań nie ma własnego tytułu. Nadasz go, naciskając kartę podczas edycji.

![Panel z kalendarzem, zadaniami, listą zakupów i tym, kto jest w domu, po angielsku](images/dashboard.png)

Panel nadąża za NotHomeAlone w ciągu kilku sekund. Służy tylko do patrzenia: odhaczaj w
NotHomeAlone.

## Automatyzacje do skopiowania

Aby użyć przykładu:

1. Otwórz **Ustawienia › Automatyzacje oraz sceny › Utwórz automatyzację › Utwórz nową
   automatyzację**.
2. W menu ⋮ u góry wybierz **Edytuj w YAML** i zastąp to, co tam jest, przykładem.
3. **Zmień nazwy** na swoje. `kowalscy` to nazwa rodziny, więc dla „Nowakowie” będzie to
   `nowakowie`. Swoje znajdziesz w **Ustawienia › Urządzenia oraz usługi › NotHomeAlone**,
   na stronie rodziny.
4. Naciśnij **Zapisz**.

**Identyfikatory encji zależą od języka,** jaki miał Home Assistant przy łączeniu. Te
przykłady są dla polskiego. Jeśli Twój był wtedy po angielsku, weź identyfikatory z
[angielskiego przewodnika](guide.md#automations-to-copy).

Aby zobaczyć, że działa, zrób w NotHomeAlone to, od czego automatyzacja się zaczyna.

### Zaakceptowano obowiązek

Pokazuje wiadomość w Home Assistant, gdy rodzic zaakceptuje obowiązek.

```yaml
alias: Zaakceptowano obowiązek
triggers:
  - trigger: event.received
    target:
      entity_id: event.kowalscy_zdarzenia_zadan
    options:
      event_type: approved
actions:
  - action: persistent_notification.create
    data:
      title: Dobra robota!
      message: >
        {{ trigger.to_state.attributes.member_name }}:
        {{ trigger.to_state.attributes.task_title }}
```

Na akceptację czeka tylko zadanie dziecka **z punktami**, i tylko gdy w NotHomeAlone
włączone są Nagrody. Dla innych zadań użyj `done` zamiast `approved`. Pozostałe rodzaje
to `created`, `undone`, `waiting_for_approval` i `sent_back`.

### Zaakceptowano obowiązek Oli

To samo dla jednej osoby. Warunek porównuje imię, więc zapisz je tak jak w NotHomeAlone. Tu
włącza gniazdko konsoli do gier.

```yaml
alias: Zaakceptowano obowiązek Oli
triggers:
  - trigger: event.received
    target:
      entity_id: event.kowalscy_zdarzenia_zadan
    options:
      event_type: approved
conditions:
  - condition: template
    value_template: >
      {{ trigger.to_state.attributes.member_name == 'Ola' }}
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.konsola_do_gier
```

### Ola jest w domu

Włącza światło w przedpokoju. Działa dla osoby, która to udostępnia, gdy
[dom jest wybrany](#wybierz-dom).

```yaml
alias: Ola jest w domu
triggers:
  - trigger: state
    entity_id: device_tracker.ola
    to: home
actions:
  - action: light.turn_on
    target:
      entity_id: light.przedpokoj
```

Uruchamia się też wtedy, gdy Ola była w domu cały czas, a NotHomeAlone dopiero teraz znów to
wie, na przykład gdy kończy się [wstrzymanie lokalizacji Oli](#co-warto-wiedzieć). Aby
uruchamiała się tylko wtedy, gdy tuż przedtem było wiadomo, że Ola jest poza domem, wstaw to
zamiast `to: home`:

```yaml
    from: not_home
    to: home
```

To pomija niektóre prawdziwe powroty: nic się nie uruchomi, gdy Ola wróci w czasie, kiedy nie
wiadomo, gdzie jest, na przykład przy wstrzymanej lokalizacji lub wyłączonym telefonie, albo
gdy Home Assistant nie ma połączenia z NotHomeAlone.

### Ola wyszła ze szkoły

Ogrzewa pokój Oli, gdy Ola wyjdzie ze szkoły. Działa dla każdego miejsca, które zaznaczył
rodzic: `szkola` to nazwa miejsca.

```yaml
alias: Ola wyszła ze szkoły
triggers:
  - trigger: event.received
    target:
      entity_id: event.szkola_przybycia_i_wyjscia
    options:
      event_type: left
conditions:
  - condition: template
    value_template: >
      {{ trigger.to_state.attributes.member_name == 'Ola' }}
actions:
  - action: climate.turn_on
    target:
      entity_id: climate.pokoj_oli
```

Gdy ktoś ma tam dotrzeć, użyj `arrived` zamiast `left`.

### Obiad gotowy

Powiadamia całą rodzinę po naciśnięciu przycisku. Przycisk to pomocnik: utwórz go w
**Ustawienia › Urządzenia oraz usługi › Pomocnicy › Utwórz pomocnika › Przycisk**.

```yaml
alias: Obiad gotowy
triggers:
  - trigger: state
    entity_id: input_button.obiad_gotowy
    not_from: unavailable
    not_to: unavailable
actions:
  - action: nothomealone.send_notification
    data:
      config_entry_id: "{{ config_entry_id('calendar.kowalscy_kalendarz') }}"
      title: Obiad gotowy
      text: Chodźcie do stołu.
      everyone: true
```

`config_entry_id` mówi, o którą rodzinę chodzi, na podstawie dowolnej z jej encji.

Aby powiadomić tylko niektórych, wstaw to zamiast `everyone: true`:

```yaml
      members:
        - "{{ device_id('Ola') }}"
        - "{{ device_id('Kuba') }}"
```

### Opróżnij pralkę

Tworzy zadanie, gdy gniazdko pralki pokaże, że skończyła.

```yaml
alias: Opróżnij pralkę
triggers:
  - trigger: numeric_state
    entity_id: sensor.pralka_moc
    below: 5
    for: "00:03:00"
conditions:
  - condition: template
    value_template: "{{ is_number(trigger.from_state.state) }}"
actions:
  - action: nothomealone.create_task
    data:
      config_entry_id: "{{ config_entry_id('todo.kowalscy_zadania_do_zrobienia') }}"
      title: Opróżnij pralkę
      category: cleaning
```

Warunek pomija gniazdko, które straciło połączenie i wróciło, bo wtedy nic się nie wyprało.
Zadanie jest dla kogokolwiek z rodziny. Aby dać je jednej osobie, dodaj na końcu
`member: "{{ device_id('Ola') }}"`, równo z `title`.

## Co warto wiedzieć

- **Nie zamykaj domu ani nie włączaj alarmu na podstawie „Wszyscy, którzy to
  udostępniają, są poza domem”.** Dotyczy to tylko osób, które to udostępniają. Ktoś,
  kto tego nie robi, może nadal być w domu.
- **Nie używaj powiadomień jako alarmów.** Przestrzegają godzin ciszy każdej osoby, więc
  w nocy mogą nie wydać dźwięku i nic nie zostanie wysłane później. Może ich być
  najwyżej 20 na godzinę i 100 dziennie, a zadań 50 dziennie.
- **„Nieznany” to nie „poza domem”.** NotHomeAlone może nie wiedzieć, gdzie ktoś jest,
  na przykład gdy jego telefon jest wyłączony. Wystarczy jedna taka osoba, żeby
  „Wszyscy, którzy to udostępniają, są poza domem” nie było prawdą.
- **Domownik, którego lokalizacja jest Wstrzymana lub Wyłączona, też jest „nieznany”, a nigdy
  „poza domem”,** od NotHomeAlone 1.32.0, dopóki lokalizacja nie będzie znów Włączona, a
  telefon nie wyśle, gdzie jest ta osoba. W tym czasie „Wszyscy, którzy to udostępniają, są
  poza domem” nie może być prawdą. Znów może, gdy będzie wiadomo, gdzie ta osoba jest, albo
  gdy wyłączy ona **Udostępniaj integracjom** i przestanie być brana pod uwagę.
- **Gdy wstrzymanie kończy się, a Ola jest w domu,** uruchamia się „Ola jest w domu”, choć Ola
  była tam już wcześniej. Tak samo jest, gdy Wyłączona lokalizacja znów jest Włączona.
  [Przykład](#ola-jest-w-domu) mówi, jak tego uniknąć i co wtedy umknie.
- **Po utracie połączenia,** nowym tokenie lub adresie albo po wybraniu domu lokalizator
  domownika zmienia się na to, gdzie jest teraz, więc „Ola jest w domu” może się
  uruchomić, choć Ola była w domu cały czas. Używaj tego do rzeczy, które nie zaszkodzą,
  gdy zdarzą się o raz za dużo, takich jak światło.
- **Wiadomość, że ktoś dotarł lub wyszedł, może się spóźnić** nawet o 30 minut, gdy telefon
  nie miał zasięgu.
- **Zdarzenie zadania, domu lub miejsca przegapione o ponad 2 minuty** niczego nie
  uruchamia, więc stare nie zaskoczy Cię po godzinach.
- **Powtarzające się zadanie** uruchamia `created` ponownie dla każdej nowej kopii.

## Późniejsze zmiany

- **Uprawnienie:** zmień je w NotHomeAlone, w Ustawienia › Integracje. Home Assistant nadąży
  w ciągu 5 minut i niczego nie trzeba ustawiać od nowa.
- **Inny dom:** naciśnij ponownie **Konfiguruj** i [wybierz go](#wybierz-dom).
- **Nazwa miejsca:** zmień ją w NotHomeAlone. Home Assistant nadąży, a automatyzacje zostaną
  bez zmian.
- **Miejsce, którego tu nie chcesz:** rodzic wyłącza w NotHomeAlone **Integracje mogą
  wiedzieć o tym miejscu**. Zniknie z Home Assistant w ciągu 5 minut.
- **Nowy token:** otwórz połączenie w NotHomeAlone, w Ustawienia › Integracje, i
  naciśnij **Nowy token** albo utwórz nowe połączenie, jeśli tamto jest zakończone. W
  Home Assistant, w **Ustawienia › Urządzenia oraz usługi**, naciśnij **Zmień
  konfigurację** na karcie rodziny i wklej token. Panele i automatyzacje zostają bez
  zmian.
- **Nowy adres:** w **Ustawienia › Urządzenia oraz usługi › NotHomeAlone** otwórz menu ⋮
  rodziny i wybierz **Rekonfiguracja**. Zostaw token pusty, aby zachować obecny.
- **Panel otwarty w tym czasie,** na przykład na tablecie na ścianie: wczytaj go ponownie po
  zmianie tokenu lub adresu. Do tego czasu karty list mogą pokazywać stare pozycje.
- **Rezygnacja:** usuń tam rodzinę i zakończ też połączenie w NotHomeAlone, w Ustawienia ›
  Integracje. Usunięcie w Home Assistant nie kończy działania tokenu.
