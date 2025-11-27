from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import landscape, letter, portrait
from pypdf import PdfReader, PdfWriter
from reportlab.lib.units import inch
from reportlab.lib import colors
from datetime import datetime
from pathlib import Path
import pandas as pd
import shutil


def join_pdfs(file1, file2, output_file):
    """
    Appends the pages of file2 to file1 and saves the result in output_file.

    :param file1: Path to the first PDF file
    :param file2: Path to the second PDF file to append
    :param output_file: Path to the output PDF file
    """
    try:
        # Read the PDFs
        reader1 = PdfReader(file1)
        reader2 = PdfReader(file2)

        # Create a PDF writer
        writer = PdfWriter()

        # Add pages from the first PDF
        for page in reader1.pages:
            writer.add_page(page)

        # Add pages from the second PDF
        for page in reader2.pages:
            writer.add_page(page)

        # Write the merged content to the output file
        with open(output_file, 'wb') as output_pdf:
            writer.write(output_pdf)

    except Exception as e:
        print(f"An error occurred: {e}")


def zip_folder(folder_path, output_zip_path):
    shutil.make_archive(output_zip_path, 'zip', folder_path)


def calculate_column_widths(data, available_width):
    """
    Calculate column widths based on the maximum content length in each column.
    """
    # Determine the maximum length of content in each column
    max_lengths = [max(len(str(row[i])) + 2 for row in data) for i in range(len(data[0]))]

    # Calculate the total width required if all columns were given their maximum width
    total_required_width = sum(max_lengths)

    # If the total required width is less than the available width, distribute the extra space proportionally
    if total_required_width < available_width:
        extra_space = available_width - total_required_width
        # Distribute extra space proportionally based on max_lengths
        col_widths = [max_length + (extra_space * max_length / total_required_width) for max_length in max_lengths]
    else:
        # If the content is too wide, scale down the widths proportionally
        scaling_factor = available_width / total_required_width
        col_widths = [max_length * scaling_factor for max_length in max_lengths]

    return col_widths


def generate_report(
        data_df: pd.DataFrame,
        title: list,
        output_folder: str,
        file_name: str,
        voronoi_file=None,
        page_orientation='portrait'):
    """
    Convert a Pandas DataFrame into a table in a PDF
    file with reduced margins and include a footer
    with the current date and time.

    Args:
        :param page_orientation:
        :param voronoi_file:
        :param data_df:
        :param output_folder:
        :param title:
        :param file_name:
    """

    path = Path(output_folder)
    path.mkdir(parents=True, exist_ok=True)

    pdf_path = f'{output_folder}/{file_name.replace("/", "-")}.pdf'

    if page_orientation == 'landscape':
        page_size = landscape(letter)
    else:
        page_size = portrait(letter)

    # Create a PDF document with reduced margins and a horizontal layout
    pdf = SimpleDocTemplate(
        pdf_path,
        pagesize=page_size,
        leftMargin=30,  # Reduce left margin
        rightMargin=30,  # Reduce right margin
        topMargin=30,  # Reduce top margin
        bottomMargin=30  # Increase bottom margin to leave space for footer
    )

    # Change the column names to title formats
    new_column_names = {i: i.title() for i in data_df.columns.tolist()}
    data_df.rename(columns=new_column_names, inplace=True)

    # Convert DataFrame to a list of lists (including header)
    data_df = data_df.fillna('')
    data = [data_df.columns.to_list()] + data_df.values.tolist()

    # Calculate the available width for the table
    available_width = pdf.width - pdf.leftMargin - pdf.rightMargin

    # Calculate column widths based on content
    col_widths = calculate_column_widths(data, available_width)

    # Create the Table object
    table = Table(
        data,
        colWidths=col_widths,
        hAlign='CENTER',
        rowHeights=15
    )

    # Apply styles to the table
    style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),  # Header background
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),  # Header text color
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),  # Left-align all cells
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),  # Header font
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),  # Body font
        ('FONTSIZE', (0, 0), (-1, -1), 6.5),  # Font size
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),  # Vertically align to the middle
        ('GRID', (0, 0), (-1, -1), 1, colors.black),  # Grid lines
    ])
    table.setStyle(style)

    # Create the heading as Paragraphs
    heading_style = ParagraphStyle(
        name='Heading',
        fontName='Helvetica-Bold',
        fontSize=12,  # Font size
        leading=10,  # Line spacing
        alignment=1,  # 1 means center-aligned
        textColor=colors.black,  # Custom text color (blue)
        spaceAfter=10  # Space after the heading
    )

    heading = [Paragraph(line, heading_style) for line in title]

    centered_italic_style = ParagraphStyle(
        name='CenteredItalic',
        parent=getSampleStyleSheet()['Normal'],  # Base it on the 'Normal' style
        alignment=1,  # 1 means center-aligned
        fontName='Helvetica-Oblique',  # Use italic font
        fontSize=10,  # Set font size
        leading=12  # Set line spacing
    )

    date_time = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    time_generated = [Paragraph(f'(Generated on: {date_time})', centered_italic_style)]

    # Add the heading, some space, and the table
    elements = (
        heading + time_generated + [Spacer(1, 0.1 * inch), table]
    )

    pdf.build(elements)

    if voronoi_file is not None:
        join_pdfs(pdf_path, voronoi_file, pdf_path)

    return pdf_path
