export type Session={officerId?:string;role?:string;roleName?:string;scopeName?:string;preview?:boolean};
export function session():Session|null{try{return JSON.parse(sessionStorage.getItem("ssbCommandSession")||"null")}catch{return null}}
export const API_BASE=import.meta.env.VITE_API_BASE_URL||"";
export async function api<T>(url:string,options?:RequestInit):Promise<T>{const response=await fetch(`${API_BASE}${url}`,{credentials:"include",headers:{"Content-Type":"application/json",...(options?.headers||{})},...options});if(!response.ok)throw new Error(await response.text()||response.statusText);return response.json() as Promise<T>}
