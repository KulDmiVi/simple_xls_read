from tkinter import filedialog
import csv

from utils.logging_utils import get_logger

logger = get_logger(__name__)


def read_csv_file(keys, delimiter='|'):
    filepath = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
    if not filepath:
        logger.warning("Файл CSV не выбран")
        return []

    logger.info("Чтение CSV-файла: %s", filepath)
    data = []
    with open(filepath, mode='r', encoding='utf-8') as file:
        reader = csv.DictReader(file, delimiter=delimiter)
        for row in reader:
            data.append({key: row[key] for key in keys})
    logger.info("Из файла %s прочитано строк: %d", filepath, len(data))
    return data

