"""
BL File Generator Service
Creates Excel files for BL (Bill of Lading) and stores them in Generated_BLs folder.
"""

import os
from src.shared.constants import SUPPLIER_NAME
from src.shared.env import output_root
from datetime import datetime, timedelta
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


class BLFileGenerator:
    """Generates and stores BL Excel files"""
    
    # Base folder for generated BLs (relative to project root)
    BASE_FOLDER = "Generated_BLs"
    
    @staticmethod
    def ensure_folder_exists(project_root: str = None) -> str:
        """Create Generated_BLs folder if it doesn't exist"""
        if project_root is None:
            project_root = str(output_root())
        
        folder_path = os.path.join(project_root, BLFileGenerator.BASE_FOLDER)
        os.makedirs(folder_path, exist_ok=True)
        return folder_path
    
    @staticmethod
    def simulate_delivery_date(bc_expected_date: datetime) -> datetime:
        """
        Simulate delivery date based on BC expected date.
        
        Variations:
        - 70% on time (same date)
        - 15% early (1-2 days early)
        - 15% late (1-2 days late)
        """
        import random
        
        choice = random.random()
        
        if choice < 0.70:
            # On time
            return bc_expected_date
        elif choice < 0.85:
            # Early (1-2 days)
            days = random.randint(1, 2)
            return bc_expected_date - timedelta(days=days)
        else:
            # Late (1-2 days)
            days = random.randint(1, 2)
            return bc_expected_date + timedelta(days=days)
    
    @staticmethod
    def create_bl_excel(
        bc_reference: str,
        bl_reference: str,
        commande_id: str,
        bc_date: datetime,
        expected_date: datetime,
        bidon_ids: list,
        total_weight_kg: float,
        project_root: str | None = None,
        delivery_date: datetime | None = None,
    ) -> dict:
        """
        Create BL Excel file with all details.
        
        Returns:
            dict: {
                "filename": "BL-2025-0001_2025-12-09.xlsx",
                "filepath": "C:\\...\\Generated_BLs\\BL-2025-0001_2025-12-09.xlsx",
                "bl_reference": "BL-2025-0001",
                "simulated_delivery_date": "2025-12-09",
                "bidon_count": 10,
                "bidon_ids": ["BID-2025-12-0001", ...]
            }
        """
        # Ensure folder exists
        folder_path = BLFileGenerator.ensure_folder_exists(project_root)
        
        # Use provided delivery date when available to keep IDs and files aligned
        delivery_date = delivery_date or BLFileGenerator.simulate_delivery_date(expected_date)
        
        # Create workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Bon de livraison"
        
        # Styling
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF", size=12)
        title_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
        title_font = Font(bold=True, size=11)
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Title
        ws.merge_cells('A1:F1')
        title_cell = ws['A1']
        title_cell.value = "BON DE LIVRAISON (BL)"
        title_cell.font = Font(bold=True, size=14)
        title_cell.alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 25
        
        # Header info
        row = 3
        info_fields = [
            ("Référence BL :", bl_reference),
            ("Référence BC :", bc_reference),
            ("Commande :", commande_id),
            ("Fournisseur :", SUPPLIER_NAME),
            ("Date du BC :", bc_date.strftime("%Y-%m-%d")),
            ("Livraison prévue :", expected_date.strftime("%Y-%m-%d")),
            ("Livraison réelle :", delivery_date.strftime("%Y-%m-%d")),
            ("Poids total (kg) :", str(total_weight_kg)),
            ("Nombre de bidons :", str(len(bidon_ids))),
        ]
        
        for label, value in info_fields:
            ws[f'A{row}'].value = label
            ws[f'A{row}'].font = title_font
            ws[f'A{row}'].fill = title_fill
            ws[f'B{row}'].value = value
            ws[f'B{row}'].border = border
            row += 1
        
        # Bidon table
        row += 1
        headers = ["N°", "Bidon", "BL", "Poids déclaré (kg)", "Statut"]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = border
        
        row += 1
        for i, bidon_id in enumerate(bidon_ids, 1):
            ws[f'A{row}'].value = i
            ws[f'B{row}'].value = bidon_id
            ws[f'C{row}'].value = bl_reference
            ws[f'D{row}'].value = 30.0
            ws[f'E{row}'].value = "Reçu"
            
            for col in ['A', 'B', 'C', 'D', 'E']:
                ws[f'{col}{row}'].border = border
                ws[f'{col}{row}'].alignment = Alignment(horizontal='center', vertical='center')
            
            row += 1
        
        # Set column widths
        ws.column_dimensions['A'].width = 22
        ws.column_dimensions['B'].width = 20
        ws.column_dimensions['C'].width = 20
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 15
        ws.column_dimensions['F'].width = 20
        
        # Save file
        filename = f"BL-{bl_reference.split('-')[1]}-{bl_reference.split('-')[2]}_{delivery_date.strftime('%Y-%m-%d')}.xlsx"
        filepath = os.path.join(folder_path, filename)
        wb.save(filepath)
        
        return {
            "filename": filename,
            "filepath": filepath,
            "bl_reference": bl_reference,
            "simulated_delivery_date": delivery_date.strftime("%Y-%m-%d"),
            "bidon_count": len(bidon_ids),
            "bidon_ids": bidon_ids
        }
    
    @staticmethod
    def list_bl_files(project_root: str = None) -> list:
        """List all BL files in Generated_BLs folder"""
        folder_path = BLFileGenerator.ensure_folder_exists(project_root)
        
        files = []
        for file in os.listdir(folder_path):
            if file.endswith('.xlsx'):
                filepath = os.path.join(folder_path, file)
                files.append({
                    "filename": file,
                    "filepath": filepath,
                    "created": datetime.fromtimestamp(os.path.getctime(filepath)).isoformat()
                })
        
        return sorted(files, key=lambda x: x['created'], reverse=True)
    
    @staticmethod
    def get_folder_path(project_root: str = None) -> str:
        """Get absolute path to Generated_BLs folder"""
        return BLFileGenerator.ensure_folder_exists(project_root)
