name: Mersinggun Auto Scanner

on:
  schedule:
    - cron: '*/15 * * * *'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  scan:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install pandas requests pytz websocket-client git+https://github.com/baselsm/tvdatafeed.git

      - name: Run Mersinggun Scanner
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
        run: echo "n" | python auto_scanner.py

      - name: Save state and weekly scoreboard
        run: |
          git config --local user.email "action@github.com"
          git config --local user.name "GitHub Action"
          git add last_alerts.json weekly_stats.json scoreboard.txt
          git diff --quiet && git diff --staged --quiet || git commit -m "Update alerts and weekly scoreboard"
          git push
