# Admin assistant

The admin portal gets an assistant. A user asks it to summarise an order, and it answers with a short summary written by a language model.

- The model is called from a new Lambda, through a function `summarise(order: dict) -> str`. Tests stub the model call.
- The admin BFF exposes the command `summarise-order`, which takes an order id, loads the order from the orders service and returns the summary.
- More commands will come later.
