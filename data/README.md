# Data

## `orders.parquet`: real orders

98,666 orders from the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). This file and anything made from it keep that licence. Rebuild it with `desk extract <folder>`.

| Column | Meaning |
|---|---|
| `order` | first 12 characters of the published order id |
| `status` | last known status |
| `bought` | day the customer ordered |
| `pickup_by` | last day the seller could hand it to the courier (the earliest, if there were several items) |
| `picked` | day the courier got it |
| `delivered` | day the customer got it |
| `promised` | date the customer was given |

I cut times down to days, and left out 775 orders with no items. No customer, seller or price is included.

## `inbox/`: made-up portal files

Five products, 19 order lines from three portals, 12 invoice lines and 12 delivery receipts. I wrote them to show the checks, with mistakes planted on purpose. No real company, buyer or price is in them.
