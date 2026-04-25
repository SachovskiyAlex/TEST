# AgroCalc: AWS Setup

## What is already implemented

- The app can now authenticate users against the online MySQL database.
- Passwords are not stored in plain text. The app stores only a salted password hash.
- On first launch, if the `users` table is empty, AgroCalc asks you to create the first administrator.
- Database connection settings are read from environment variables, so the same build can work with local MySQL or AWS RDS MySQL.

## Recommended AWS architecture

- Database: Amazon RDS for MySQL
- App users: stored in the `users` table inside the same MySQL database
- Encryption in transit: SSL/TLS between AgroCalc and RDS

This is the fastest path for your current desktop Tkinter app because it does not require building a separate API server first.

## Environment variables

Set these before launching the app:

```powershell
$env:AGRO_DB_HOST = "your-rds-endpoint.rds.amazonaws.com"
$env:AGRO_DB_PORT = "3306"
$env:AGRO_DB_NAME = "agro_calc"
$env:AGRO_DB_USER = "admin"
$env:AGRO_DB_PASSWORD = "your-strong-password"
$env:AGRO_DB_SSL_CA = "C:\path\to\global-bundle.pem"
$env:AGRO_DB_SSL_VERIFY_CERT = "true"
$env:AGRO_DB_SSL_VERIFY_IDENTITY = "true"
python main.py
```

Optional bootstrap variables:

```powershell
$env:AGRO_ADMIN_USERNAME = "admin"
$env:AGRO_ADMIN_PASSWORD = "ChangeMe123!"
$env:AGRO_ADMIN_FULL_NAME = "Administrator"
```

If these bootstrap variables are not set, the app will ask you to create the first administrator on first launch.

## AWS Console steps

1. Open `Amazon RDS`.
2. Create a new `MySQL` database instance.
3. Save the master username, password, endpoint, and port.
4. For a desktop app connection from your PC, set the DB as publicly reachable only if needed.
5. In the security group, allow inbound `TCP 3306` only from your current public IP address.
6. Download the RDS CA bundle and point `AGRO_DB_SSL_CA` to that file.
7. In the DB parameter group, enable `require_secure_transport=ON` if you want to force TLS for every connection.

## Important security note

For a production-grade multi-user system, the best long-term design is:

- RDS MySQL for data
- a backend API for business logic
- Cognito or another identity provider for authentication

For the current desktop app, direct RDS access is acceptable as a first stage, but it is less secure than using a backend API because the desktop app still needs database connection credentials.

## Official AWS docs

- RDS MySQL tutorial: https://docs.aws.amazon.com/hands-on/latest/create-mysql-db/create-mysql-db.html
- RDS MySQL SSL/TLS: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/mysql-ssl-connections.html
- Require TLS for MySQL: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/mysql-ssl-connections.require-ssl.html
- General RDS SSL/TLS guide: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html
- Cognito user pools overview: https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools.html
