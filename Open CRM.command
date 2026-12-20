#!/bin/bash
# Double-click to open the Gethired CRM (with Approve / Skip and the Done reviewing checkbox). Close this window to stop it.
cd "$(dirname "$0")"
python3 crm.py serve
