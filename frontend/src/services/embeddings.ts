import {request} from "./tickets"

export type Stats = {
  eligible:number; embedded:number; pending:number; bytes:number; historical:number
  dimensions:number; model:string; revision:string; provider:string
}
export type Run = {id:string; saved:number; failed:number; created_at:string; model_name:string; model_revision:string}
export type Preview = {examples:string[]; similarity:number[]}
const base = "admin/embeddings/"
export const summary = ()=>request<Stats>(base+"summary")
export const runs = ()=>request<Run[]>(base+"runs")
export const preview = ()=>request<Preview>(base+"preview","POST")
export const processBatch = ()=>request<{done:boolean;saved:number}>(base+"process","POST")
