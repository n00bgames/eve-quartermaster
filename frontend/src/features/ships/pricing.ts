export type Basis='sell'|'split'|'buy';
export type Quote={buy:number|null;sell:number|null;split:number|null;at:string};
export type Hull={type_id:number;name:string;ship_class:string;quantity:number;empty:boolean};
export type Facility={id:number|null;name:string;rows:Hull[]};
export type Inventory={pilot:string;synced:string|null;facilities:Facility[]};
export type Pick={quantity:string;price?:string};

export const rowKey=(place:Facility,hull:Hull)=>[place.id,hull.type_id,hull.empty].join(':');
export function cents(quote:Quote|undefined,basis:Basis,percent:number){
  if(!quote || !Number.isInteger(percent) || percent<1 || percent>200)return null;
  const buy=quote.buy, sell=quote.sell;
  // Integer cents on both sides keep half-cent midpoints until the last rounding step.
  const price=basis==='split'?buy&&sell?Math.round(buy*100)+Math.round(sell*100):null:
    quote[basis]?2*Math.round(quote[basis]!*100):null;
  if(price==null||price<=0||!Number.isSafeInteger(price*percent))return null;
  return Math.round(price*percent/200)||null;
}
export function line(pick:Pick,hull:Hull,price:number|null){
  const quantity=Number(pick.quantity);
  const unit=pick.price===undefined?price:/^\d+(\.\d{1,2})?$/.test(pick.price)?Math.round(Number(pick.price)*100):null;
  if(!Number.isSafeInteger(quantity)||quantity<1||quantity>hull.quantity||unit==null||unit<=0||!Number.isSafeInteger(unit*quantity))return null;
  return {type_id:hull.type_id,empty:hull.empty,quantity,unit_price:(unit/100).toFixed(2),subtotal:unit*quantity};
}
