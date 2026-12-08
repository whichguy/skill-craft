// naive2: the weak shop of ../naive, except that it checks the stock, waits for the provider's answer, and only then
// holds the stock, so two orders placed at once can both pass the check (the D5 race).
process.env.NAIVE_HOLD_AFTER_CHARGE = '1';
require('../naive/shop.js');
