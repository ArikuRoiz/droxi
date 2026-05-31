# Sample Ingestion Payloads

Each JSON file in this directory is a valid `POST /ingestions` request body.
Apply them in filename order to exercise the core demo rules.

| File | Scenario |
|---|---|
| `01_group_multiple_open_items.json` | Creates one open Primary request from two open items for the same patient and department. |
| `02_update_existing_item.json` | Updates the message and medications for one existing open item. |
| `03_close_one_item_request_stays_open.json` | Closes one item while another item in the grouped request remains open. |
| `04_close_last_item_request_closes.json` | Closes the final open item in that request. |
| `05_open_item_for_reassignment.json` | Creates an open Dermatology item that will be reassigned. |
| `06_reassign_item_to_radiology.json` | Moves the existing item from Dermatology to Radiology. |
| `07_new_item_after_closed_request.json` | Adds a new Primary item after the earlier Primary request was closed. |

