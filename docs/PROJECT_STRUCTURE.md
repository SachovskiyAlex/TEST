# Структура проєкту AgroCalc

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
|-- docs/
|   |-- CHAPTER_3_INSERT.md
|   `-- PROJECT_STRUCTURE.md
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

`src/` містить основний вихідний код програми.

`dist/AgroCalc/` містить готову портативну збірку, зокрема `AgroCalc.exe`.

`config/`, `certs/`, `assets/` і `scripts/` містять відповідно конфігурацію, сертифікати, графічні ресурси та сценарії збірки.
