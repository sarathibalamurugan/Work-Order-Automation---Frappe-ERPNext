import frappe
from erpnext.manufacturing.doctype.work_order.work_order import make_stock_entry
@frappe.whitelist()
def create_work_order(doc, method):
    for item in doc.items:
        
        item_doc = frappe.get_doc("Item", item.item_code)
        if item_doc.is_stock_item:
            bom_no = frappe.db.get_value("BOM", {
            "item": item.item_code,
            "is_default": 1,
            "is_active": 1
            })

            if bom_no:
                bom_doc = frappe.get_doc("BOM", bom_no)
                raw_materials = bom_doc.items

                
                wo = frappe.new_doc("Work Order")
                wo.production_item = item.item_code
                wo.qty = item.qty
                wo.bom_no = bom_no
                wo.source_warehouse = "Stores - P"
                wo.fg_warehouse ="Finished Goods - P"
                wo.sales_order = doc.name
                wo.sales_order_item = item.name
                wo.set_work_order_operations()
                wo.company = doc.company
                wo.wip_warehouse = "Work In Progress - P"
                wo.planned_start_date = frappe.utils.now()

                

                wo.save()
                wo.submit()
                
                frappe.msgprint(f"Work Order created for {item.item_code}, Qty: {item.qty}")
                
                
                

                se=frappe.new_doc("Stock Entry")
                
                se.stock_entry_type = "Material Transfer for Manufacture"
                se.work_order = wo.name
                se.from_bom = 1
                se.completed_qty = wo.qty
                se.bom_no = wo.bom_no
                se.to_warehouse = wo.wip_warehouse
                for rm in raw_materials:
                    se.append('items', {
                        's_warehouse': wo.source_warehouse,
                        't_warehouse': wo.wip_warehouse,
                        'item_code': rm.item_code,
                        'qty': rm.qty * wo.qty,
                        'basic_rate': rm.rate
                    })
                
                se.save()
                se.submit()
                frappe.msgprint(f"Stock Entry created for Work Order {wo.name}")


                wo.db_set("status", "In Process")


                # FETCH and COMPLETE existing job cards in BOM operation order
                job_cards = frappe.get_all("Job Card", filters={"work_order": wo.name}, fields=["name", "operation"])

                # Create a mapping for easy lookup
                job_card_map = {jc["operation"]: jc["name"] for jc in job_cards}
                bom_doc = frappe.get_doc("BOM", bom_no)
                for operation in bom_doc.operations:
                    op_name = operation.operation
                    jc_name = job_card_map.get(op_name)

                    if jc_name:
                        job_card = frappe.get_doc("Job Card", jc_name)
                        
                        
                        
                        # Optional: Add dummy time logs if required
                        if not job_card.time_logs:
                            job_card.append("time_logs", {
                                "from_time": frappe.utils.now_datetime(),
                                "to_time": frappe.utils.now_datetime(),
                                "completed_qty": wo.qty,
                                
                                "employee": "HR-EMP-00001",  # Replace with actual employee ID
                            })
                        job_card.status = "Completed"

                        job_card.submit()
                        frappe.msgprint(f"Job Card '{jc_name}' for Operation '{op_name}' marked as Completed.")
                    else:
                        frappe.msgprint(f"No Job Card found for Operation '{op_name}'")
                    

                 # Manufacture Finish
                

                finish = frappe.new_doc("Stock Entry")
                finish.stock_entry_type = "Manufacture"
                finish.from_bom = 1
                finish.fg_completed_qty = wo.qty
                finish.bom_no = wo.bom_no
                finish.from_warehouse = wo.wip_warehouse
                finish.to_warehouse = wo.fg_warehouse

                for rm in raw_materials :
                    finish.append('items', {
                        's_warehouse' : wo.wip_warehouse,
                        'item_code': rm.item_code,
                        'qty': rm.qty * wo.qty,
                        'basic_rate': rm.rate
                    })
                
                finish.append('items', {
                    't_warehouse': wo.fg_warehouse,
                    'item_code': bom_doc.item,
                    'qty': wo.qty,
                    'basic rate': bom_doc.raw_material_cost  
                })
                finish.save()
                finish.submit()

                wo.db_set("status", "Completed", update_modified=False)


            else:
                frappe.msgprint("No BOM found")
        else:
            frappe.msgprint("No item")
         