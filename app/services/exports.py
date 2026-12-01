import csv
from io import BytesIO, StringIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def safe_cell(value):
    if isinstance(value, str) and value[:1] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + value
    return value


def export_roster(data, format):
    header = ['Employee', 'Pod', 'Date', 'Status', 'Assignments', 'Locked', 'Conflict']
    rows = [[r['name'], r['pod'], d['date'], d['code'], '; '.join(a['label'] for a in d['assignments']), d['locked'], d['conflict']] for r in data['rows'] for d in r['days']]
    if format == 'csv':
        stream = StringIO(newline='')
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows([[safe_cell(c) for c in row] for row in rows])
        return stream.getvalue().encode('utf-8-sig'), 'text/csv'
    wb = Workbook()
    ws = wb.active
    ws.title = 'Employee roster'
    ws.append(header)
    for row in rows:
        ws.append([safe_cell(c) for c in row])
    cov = wb.create_sheet('Process coverage')
    cov.append(['Date', 'Brand / Process', 'Required', 'Valid allocated', 'Shortage'])
    for c in data['coverage']:
        cov.append([c['on_date'], safe_cell(c['label']), c['required'], c['allocated'], c['shortage']])
    for sheet in (ws, cov):
        sheet.freeze_panes = 'A2'
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.fill = PatternFill('solid', fgColor='153D64')
            cell.font = Font(color='FFFFFF', bold=True)
        for column in sheet.columns:
            letter = column[0].column_letter
            sheet.column_dimensions[letter].width = min(70, max(len(str(c.value or '')) for c in column) + 3)
    stream = BytesIO()
    wb.save(stream)
    return stream.getvalue(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
