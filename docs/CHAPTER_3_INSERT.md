# Фрагмент для розділу 3.1

## Рисунок 3.1 - Структура файлів програмного проєкту

На рисунку 3.1 доцільно подати структуру проєкту AgroCalc у середовищі розробки або файловому менеджері.

```text
Agrocalc_integrated_clean/
|-- assets/
|   `-- icon.ico
|-- certs/
|   `-- global-bundle.pem
|-- config/
|   `-- agrocalc.env.example
|-- dist/
|   `-- AgroCalc/
|       |-- AgroCalc.exe
|       |-- agrocalc.env
|       |-- certs/
|       `-- _internal/
|-- scripts/
|   `-- build_release.ps1
|-- src/
|   |-- config_loader.py
|   |-- database.py
|   |-- main.py
|   `-- security.py
|-- README.md
`-- requirements.txt
```

Файли програмного проєкту розподілено за функціональним призначенням. Каталог `src` містить вихідний код застосунку, `assets` - графічні ресурси, `config` - приклад конфігураційного файла, `certs` - сертифікати для захищеного підключення до бази даних, `scripts` - службові сценарії збірки, а `dist/AgroCalc` - готову портативну версію програми з виконуваним файлом `AgroCalc.exe`.

## Лістинг 3.1 - Фрагмент запуску головного вікна програми

```python
import tkinter as tk

from config_loader import load_runtime_config
from database import init_database


class AgroCalcApp:
    def __init__(self):
        load_runtime_config()
        init_database()

        self.root = tk.Tk()
        self.root.title("AgroCalc")

        # Ініціалізація основних елементів інтерфейсу програми
        self.setup_ui()

    def setup_ui(self):
        pass

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    AgroCalcApp().run()
```

У наведеному фрагменті спочатку завантажується конфігурація програми та ініціалізується підключення до бази даних. Після цього створюється головне вікно Tkinter, задається назва застосунку та запускається головний цикл обробки подій. Така послідовність забезпечує підготовку середовища перед відкриттям інтерфейсу користувача.
