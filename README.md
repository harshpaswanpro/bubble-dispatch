# Bubble Dispatch

> **Which orders should you chase today?** Sorting by promised date finds 47% more late orders with the same 20 calls.

**Same 20 calls a day, 47% more late orders found in time.** This is an order desk that follows every order from the portal file to the signed delivery proof, and picks which ones to chase each morning.

**[Step into the wash-house](https://harshpaswanpro.github.io/bubble-dispatch/)**

![Tour of the wash-house](assets/tour.gif)

## The problem

A consumer brand gets orders from many marketplaces and distributors, each with its own file layout. Someone copies them into one sheet, checks stock, plans dispatch, calls couriers, collects delivery proof and compares what was ordered, billed and received. One missed line means a late order, a wrong bill or a payment held back.

There is never time to chase every order, so I also asked: **which orders should you call about first?**

## What it found

I replayed every day from 1 January to 14 August 2018 on real orders. Each morning, a rule picks 20 orders still on the road with at least 2 days left. It can only use what was known that morning.

| Who to call first | Late orders found in time | Calls that hit a late order | Days of notice |
|---|---|---|---|
| **Nearest promised date** | **57%** | **57%** | 3 |
| Risk score learned from past orders | 56% | 56% | 3 |
| Longest on the road | 39% | 39% | 6 |
| Any order | 16% | 17% | 10 |

- **Sorting by promised date beat sorting by age** by 18 points (likely range 13 to 24), out of 4,468 late orders.
- **The learned score was no better than a plain sort**, so the desk uses the sort. Anyone can do it in Excel.
- **Missed pickup is a warning sign.** 26% of those orders came late, against 6% of the rest. Still, only 22% of late orders had missed pickup.

![Late orders found by each rule](assets/rules.png)

## Use it

```
pip install -e .
desk intake                    # one clean order sheet, and what to fix
desk dispatch                  # stock to the earliest delivery slot, in full cases
desk match                     # sent, invoiced, delivered, signed
desk chase --on 2018-06-20     # today's calls
desk study                     # replay every day again
desk report                    # Excel tracker, chart and the page
```

To add a portal, name its columns in `config.yml`. No code change is needed.

`reports/daily_tracker.xlsx` is ready for daily work:

| Sheet | Use |
|---|---|
| Orders | every portal in one layout, with a plain note on each problem |
| Dispatch | what to send, short units, label and pickup status |
| Matching | type over a number and the result and action update by formula |
| Chase today | 20 orders, with a message ready to send to the courier |
| Which rule works | the table above for 10, 20, 40 and 80 calls |

## What it checks

- **Orders:** unknown product, part cases, price off the list, bad PIN code, unreadable date, repeated line, delivery before order date
- **Deliveries:** no signed proof, billed too much, short delivery, missing invoice, extra units delivered
- **Records:** marked delivered with no date, cancelled but delivered, sent and never delivered

## Limits

- **Finding a late order is not the same as saving it.** The data does not say what a call would have changed.
- **The promised-date rule gives less notice:** 3 days, against 6 for the oldest first.
- **These are single-customer orders in Brazil.** Deliveries to Indian warehouses run on booked slots, so run `desk study` on your own orders before you trust the numbers.
- **The portal files, invoices and receipts are made up** to show the checks. The orders used for the chase study are real.

## Data

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0. See [data/README.md](data/README.md) for what I kept.

## Project map

| Path | What is there |
|---|---|
| `src/bubbledesk` | intake, dispatch, matching, chase list, study, workbook and page |
| `tests` | 39 tests, run on every push |
| `config.yml` | portals, call limit, study dates |
| `docs/index.html` | the 3D page, one file, no libraries |

Built with AI assistance. Code is under the MIT licence.

**[See all my projects](https://harshpaswanpro.github.io/)** in one room.
