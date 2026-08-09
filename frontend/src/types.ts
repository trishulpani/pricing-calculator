export type DiscountType = "none" | "percent" | "fixed";
export type DocumentStatus = "draft" | "finalized";

export interface LineItemInput {
  description: string;
  quantity: number;
  unit_price: string;
  discount_type: DiscountType;
  discount_value?: string | null;
  tax_percent?: string | null;
}

export interface LineItem {
  id: number;
  description: string;
  quantity: number;
  unit_price: string;
  discount_type: DiscountType;
  discount_value: string | null;
  tax_percent: string | null;
  subtotal: string;
  discount_amount: string;
  tax_amount: string;
  line_total: string;
}

export interface DocumentSummary {
  id: number;
  title: string;
  customer: string;
  issue_date: string;
  status: DocumentStatus;
  subtotal: string;
  total_discount: string;
  total_tax: string;
  grand_total: string;
}

export interface DocumentDetail extends DocumentSummary {
  lines: LineItem[];
}

export interface ReportSummary {
  document_count: number;
  sum_grand_total: string;
  sum_total_tax: string;
  sum_total_discount: string;
  from_date: string;
  to_date: string;
}

export interface User {
  id: number;
  email: string;
}
