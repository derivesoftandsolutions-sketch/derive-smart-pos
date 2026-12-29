import {
  LayoutDashboard, Users, ChartColumnStacked, Box, BadgeIndianRupee, ReceiptText, BookOpen, HandCoins, Settings, UserCircle, Shirt, Ruler, Percent,
  Coins, Amphora, Layers, Boxes, PackageOpen, Store, Printer, FileText, Send, Mail, Gift, Database, Truck, MonitorSmartphone, Undo2, Wallet, FileSpreadsheet, Ticket, Video, BadgeCheck, Shield, Wheat, Tag, type LucideIcon,
} from "lucide-react";

export interface NavLink { name: string; href: string; icon: LucideIcon; permission?: string; console?: boolean; feature?: "oilmill" }   // console: only on the developer's own server
export interface NavGroup { name: string; icon: LucideIcon; children: NavLink[] }
export type NavEntry = NavLink | NavGroup;
export const isGroup = (e: NavEntry): e is NavGroup => "children" in e;

// One list drives the sidebar. When a module is built its page replaces the "coming soon" placeholder; nothing here changes.
export const ADMIN_NAV: NavEntry[] = [
  { name: "Dashboard", href: "/admin/dashboard", icon: LayoutDashboard },
  { name: "POS", href: "/admin/pos", icon: BadgeIndianRupee, permission: "pos.use" },
  {
    name: "Invoice", icon: ReceiptText, children: [
      { name: "Invoice", href: "/admin/invoice", icon: ReceiptText, permission: "pos.use" },
      { name: "Returns", href: "/admin/returns", icon: Undo2, permission: "pos.use" },
      { name: "Shift", href: "/admin/shifts", icon: Wallet, permission: "pos.use" },
      { name: "Customers", href: "/admin/customers", icon: HandCoins, permission: "customers.use" },
      { name: "Purchases", href: "/admin/purchases", icon: Truck, permission: "purchases.manage" },
      { name: "Ledger", href: "/admin/ledger", icon: BookOpen, permission: "reports.view" },
      { name: "GST", href: "/admin/gst", icon: FileSpreadsheet, permission: "reports.view" },
      { name: "Offers", href: "/admin/offers", icon: Gift, permission: "offers.manage" },
      { name: "Gift cards", href: "/admin/gift-cards", icon: Ticket, permission: "offers.manage" },
    ],
  },
  { name: "Manage People", href: "/admin/manage-cashiers", icon: Users, permission: "users.manage" },
  {
    name: "Masters", icon: Database, children: [
      { name: "Category", href: "/admin/category", icon: ChartColumnStacked, permission: "catalog.view" },
      { name: "Brand", href: "/admin/brand", icon: Shirt, permission: "masters.view" },
      { name: "Unit", href: "/admin/unit", icon: Ruler, permission: "masters.view" },
      { name: "Tax", href: "/admin/tax", icon: Percent, permission: "masters.view" },
      { name: "Currency", href: "/admin/currency", icon: Coins, permission: "masters.view" },
    ],
  },
  {
    name: "Products", icon: Box, children: [
      { name: "Products", href: "/admin/products", icon: Box, permission: "catalog.view" },
    ],
  },
  {
    name: "Oil Mill", icon: Amphora, children: [
      { name: "Batches", href: "/admin/batch", icon: Boxes, permission: "oilmill.manage", feature: "oilmill" },
      { name: "Board Price", href: "/admin/board-price", icon: Tag, permission: "oilmill.manage", feature: "oilmill" },
      { name: "Variants", href: "/admin/variants", icon: Layers, permission: "oilmill.manage", feature: "oilmill" },
      { name: "Packing Materials", href: "/admin/packing-materials", icon: PackageOpen, permission: "oilmill.manage", feature: "oilmill" },
      { name: "Job Work", href: "/admin/job-work", icon: Wheat, permission: "oilmill.manage", feature: "oilmill" },
      { name: "Oil Expeller Charges", href: "/admin/oec", icon: Amphora, permission: "oilmill.manage", feature: "oilmill" },
      { name: "Oil Reports", href: "/admin/oil-reports", icon: ChartColumnStacked, permission: "oilmill.manage", feature: "oilmill" },
    ],
  },
  { name: "Counters", href: "/admin/counters", icon: MonitorSmartphone, permission: "counters.manage" },
  {
    name: "Communication", icon: Mail, children: [
      { name: "Meetings", href: "/admin/meetings", icon: Video, permission: "meetings.join" },
      { name: "Messages", href: "/admin/messages", icon: Mail },
      { name: "Subscription", href: "/admin/subscription", icon: BadgeCheck, permission: "settings.manage" },
    ],
  },
  { name: "Developer console", href: "/admin/console", icon: Shield, permission: "console.manage", console: true },
  {
    name: "Settings", icon: Settings, children: [
      { name: "Store Settings", href: "/admin/store-settings", icon: Store, permission: "settings.manage" },
      { name: "Printer Settings", href: "/admin/printer-settings", icon: Printer, permission: "printing.view" },
      { name: "Terms", href: "/admin/terms", icon: FileText, permission: "settings.manage" },
      { name: "WhatsApp & Telegram", href: "/admin/messaging", icon: Send, permission: "messaging.manage" },
    ],
  },
  { name: "My Account", href: "/admin/account", icon: UserCircle },
];
