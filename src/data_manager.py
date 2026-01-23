"""
Excel Data Manager for Vehicle Entry/Exit Logs (FIXED VERSION)

Properly saves records to daily sheets with correct format.
"""

from datetime import datetime
from pathlib import Path
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


class ExcelDataManager:
    """
    Manages vehicle log data in Excel format.
    Creates daily sheets and properly formats data.
    """
    
    def __init__(self, file_path: str = "vehicle_log.xlsx"):
        """Initialize the data manager."""
        self.file_path = Path(file_path)
        self.headers = ['Plate Number', 'Entry Time', 'Exit Time', 'Duration', 'Event', 'Date', 'Confidence', 'Vehicle Type', 'Plate Color']
        self._ensure_file_exists()
    
    def _ensure_file_exists(self):
        """Create Excel file if it doesn't exist."""
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            
            if not self.file_path.exists():
                wb = openpyxl.Workbook()
                
                # Create today's sheet as active
                today = datetime.now().strftime('%Y-%m-%d')
                ws = wb.active
                ws.title = today
                
                # Add headers with styling
                header_font = Font(bold=True, color="FFFFFF")
                header_fill = PatternFill(start_color="E94560", end_color="E94560", fill_type="solid")
                
                for col, header in enumerate(self.headers, 1):
                    cell = ws.cell(row=1, column=col, value=header)
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = Alignment(horizontal='center')
                
                # Set column widths
                ws.column_dimensions['A'].width = 18
                ws.column_dimensions['B'].width = 15
                ws.column_dimensions['C'].width = 15
                ws.column_dimensions['D'].width = 12
                ws.column_dimensions['E'].width = 10
                ws.column_dimensions['F'].width = 12
                ws.column_dimensions['G'].width = 12
                ws.column_dimensions['H'].width = 14
                ws.column_dimensions['I'].width = 12
                
                wb.save(self.file_path)
                logger.info(f"Created Excel file: {self.file_path}")
                
        except ImportError:
            logger.warning("openpyxl not installed, using CSV")
            self._init_csv()
        except Exception as e:
            logger.error(f"Error creating Excel: {e}")
            self._init_csv()
    
    def _init_csv(self):
        """Initialize CSV fallback."""
        csv_path = self.file_path.with_suffix('.csv')
        if not csv_path.exists():
            with open(csv_path, 'w') as f:
                f.write(','.join(self.headers) + '\n')
        self.file_path = csv_path
    
    def save_record(self, record: dict) -> bool:
        """
        Save a vehicle record to Excel.
        Creates daily sheet if needed.
        """
        logger.info(f"Saving record: {record}")
        
        try:
            import openpyxl
            from openpyxl.styles import Alignment
        except ImportError:
            return self._save_csv(record)
        
        try:
            # Load workbook
            if self.file_path.exists():
                wb = openpyxl.load_workbook(self.file_path)
            else:
                wb = openpyxl.Workbook()
            
            # Get or create today's sheet
            date_str = record.get('date', datetime.now().strftime('%Y-%m-%d'))
            
            if date_str in wb.sheetnames:
                ws = wb[date_str]
            else:
                ws = wb.create_sheet(date_str)
                # Add headers
                from openpyxl.styles import Font, PatternFill
                header_font = Font(bold=True, color="FFFFFF")
                header_fill = PatternFill(start_color="E94560", end_color="E94560", fill_type="solid")
                
                for col, header in enumerate(self.headers, 1):
                    cell = ws.cell(row=1, column=col, value=header)
                    cell.font = header_font
                    cell.fill = header_fill
                
                # Set column widths
                ws.column_dimensions['A'].width = 18
                ws.column_dimensions['B'].width = 15
                ws.column_dimensions['C'].width = 15
                ws.column_dimensions['D'].width = 12
                ws.column_dimensions['E'].width = 10
                ws.column_dimensions['F'].width = 12
                ws.column_dimensions['G'].width = 12
                ws.column_dimensions['H'].width = 14
                ws.column_dimensions['I'].width = 12
            
            # Find next row
            next_row = ws.max_row + 1
            
            # Handle first row after header
            if next_row == 2 and ws.cell(row=1, column=1).value is None:
                # Add headers first
                for col, header in enumerate(self.headers, 1):
                    ws.cell(row=1, column=col, value=header)
                next_row = 2
            
            # Write data
            plate = record.get('plate_number', '')
            entry = record.get('entry_time', '')
            exit_time = record.get('exit_time', '')
            duration = record.get('duration', '')
            event = 'ENTRY' if not exit_time else 'EXIT'
            date = date_str
            confidence = record.get('confidence', '-')
            vehicle_type = record.get('vehicle_type', '-')
            plate_color = record.get('plate_color', '-')
            
            ws.cell(row=next_row, column=1, value=plate)
            ws.cell(row=next_row, column=2, value=entry)
            ws.cell(row=next_row, column=3, value=exit_time if exit_time else '-')
            ws.cell(row=next_row, column=4, value=duration if duration else '-')
            ws.cell(row=next_row, column=5, value=event)
            ws.cell(row=next_row, column=6, value=date)
            ws.cell(row=next_row, column=7, value=confidence)
            ws.cell(row=next_row, column=8, value=vehicle_type)
            ws.cell(row=next_row, column=9, value=plate_color)
            
            # Center align all cells
            for col in range(1, 10):
                ws.cell(row=next_row, column=col).alignment = Alignment(horizontal='center')
            
            # Save
            wb.save(self.file_path)
            logger.info(f"Record saved to {date_str} sheet, row {next_row}")
            return True
            
        except Exception as e:
            logger.error(f"Excel save error: {e}")
            return self._save_csv(record)
    
    def _save_csv(self, record: dict) -> bool:
        """Fallback CSV save."""
        try:
            csv_path = self.file_path.with_suffix('.csv')
            
            if not csv_path.exists():
                with open(csv_path, 'w') as f:
                    f.write(','.join(self.headers) + '\n')
            
            plate = record.get('plate_number', '')
            entry = record.get('entry_time', '')
            exit_time = record.get('exit_time', '') or '-'
            duration = record.get('duration', '') or '-'
            event = 'ENTRY' if exit_time == '-' else 'EXIT'
            date = record.get('date', datetime.now().strftime('%Y-%m-%d'))
            
            with open(csv_path, 'a') as f:
                f.write(f"{plate},{entry},{exit_time},{duration},{event},{date}\n")
            
            logger.info(f"Saved to CSV: {plate}")
            return True
            
        except Exception as e:
            logger.error(f"CSV save error: {e}")
            return False
    
    def get_records(self, date: str = None) -> List[dict]:
        """Get records from Excel."""
        try:
            import openpyxl
            return self._get_excel_records(date)
        except ImportError:
            return self._get_csv_records(date)
    
    def _get_excel_records(self, date: str = None) -> List[dict]:
        """Get records from Excel file."""
        import openpyxl
        
        if not self.file_path.exists():
            return []
        
        records = []
        
        try:
            wb = openpyxl.load_workbook(self.file_path)
            
            # Get sheets to read
            if date:
                sheets = [date] if date in wb.sheetnames else []
            else:
                sheets = [s for s in wb.sheetnames if s != 'Summary']
            
            for sheet_name in sheets:
                ws = wb[sheet_name]
                
                # Skip empty sheets
                if ws.max_row < 2:
                    continue
                
                # Read data rows
                for row in range(2, ws.max_row + 1):
                    plate = ws.cell(row=row, column=1).value
                    if plate:
                        records.append({
                            'plate_number': str(plate),
                            'entry_time': str(ws.cell(row=row, column=2).value or ''),
                            'exit_time': str(ws.cell(row=row, column=3).value or ''),
                            'duration': str(ws.cell(row=row, column=4).value or ''),
                            'event': str(ws.cell(row=row, column=5).value or ''),
                            'date': str(ws.cell(row=row, column=6).value or sheet_name),
                            'confidence': str(ws.cell(row=row, column=7).value or '-'),
                            'vehicle_type': str(ws.cell(row=row, column=8).value or '-'),
                            'plate_color': str(ws.cell(row=row, column=9).value or '-')
                        })
            
            return records
            
        except Exception as e:
            logger.error(f"Error reading Excel: {e}")
            return []
    
    def _get_csv_records(self, date: str = None) -> List[dict]:
        """Get records from CSV."""
        csv_path = self.file_path.with_suffix('.csv')
        
        if not csv_path.exists():
            return []
        
        records = []
        
        try:
            with open(csv_path, 'r') as f:
                lines = f.readlines()[1:]  # Skip header
                
                for line in lines:
                    parts = line.strip().split(',')
                    if len(parts) >= 6:
                        record = {
                            'plate_number': parts[0],
                            'entry_time': parts[1],
                            'exit_time': parts[2],
                            'duration': parts[3],
                            'event': parts[4],
                            'date': parts[5]
                        }
                        
                        if date is None or record['date'] == date:
                            records.append(record)
            
            return records
            
        except Exception as e:
            logger.error(f"CSV read error: {e}")
            return []
    
    def get_today_records(self) -> List[dict]:
        """Get today's records."""
        return self.get_records(datetime.now().strftime('%Y-%m-%d'))
    
    def search_plate(self, plate_number: str) -> List[dict]:
        """Search for a plate number."""
        all_records = self.get_records()
        plate_number = plate_number.upper()
        
        return [r for r in all_records 
                if plate_number in r.get('plate_number', '').upper()]
    
    def get_statistics(self) -> dict:
        """Get statistics."""
        try:
            records = self.get_records()
            
            entries = len([r for r in records if r.get('event') == 'ENTRY'])
            exits = len([r for r in records if r.get('event') == 'EXIT'])
            
            return {
                'total_records': len(records),
                'total_entries': entries,
                'total_exits': exits,
                'file_path': str(self.file_path)
            }
        except Exception as e:
            logger.error(f"Stats error: {e}")
            return {'total_records': 0, 'total_entries': 0, 'total_exits': 0}
    
    def export_to_csv(self, output_path: str = None) -> Optional[str]:
        """Export all data to CSV."""
        try:
            records = self.get_records()
            
            if not records:
                logger.warning("No records to export")
                return None
            
            if output_path is None:
                output_path = str(self.file_path.with_suffix('')) + '_export.csv'
            
            with open(output_path, 'w') as f:
                f.write(','.join(self.headers) + '\n')
                for r in records:
                    line = f"{r.get('plate_number','')},{r.get('entry_time','')},{r.get('exit_time','')},{r.get('duration','')},{r.get('event','')},{r.get('date','')},{r.get('confidence','-')},{r.get('vehicle_type','-')},{r.get('plate_color','-')}\n"
                    f.write(line)
            
            logger.info(f"Exported {len(records)} records to {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Export error: {e}")
            return None
    
    def clear_all(self):
        """Clear all data (for testing)."""
        try:
            if self.file_path.exists():
                self.file_path.unlink()
            self._ensure_file_exists()
            logger.info("Data cleared")
        except Exception as e:
            logger.error(f"Clear error: {e}")


def get_data_manager(file_path: str = "vehicle_log.xlsx") -> ExcelDataManager:
    """Factory function."""
    return ExcelDataManager(file_path=file_path)
