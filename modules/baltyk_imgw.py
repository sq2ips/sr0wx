# by SQ2IPS
import logging
from sr0wx_module import SR0WXModule

from datetime import datetime


class BaltykImgw(SR0WXModule):
    """Moduł pobierający komunikat o stanie i prognizie na obszar bałtyku"""

    def __init__(self, service_url, language, region_id):
        self.__service_url = service_url
        self.__language = language
        self.__region_id = region_id
        self.__logger = logging.getLogger(__name__)
    def TrimPl(self, text):
        text = (
            text.lower()
            .replace(("ą"), "a_")
            .replace(("ć"), "c_")
            .replace(("ę"), "e_")
            .replace(("ł"), "l_")
            .replace(("ń"), "n_")
            .replace(("ó"), "o_")
            .replace(("ś"), "s_")
            .replace(("ź"), "x_")
            .replace(("ż"), "z_")
            .replace(":", "")
            .replace(",", "")
            .replace(".", " _ ")
            .replace(" - ", "_")
        )
        return text

    def request(self, url):
        r = self.requestData(url, self.__logger)
        #r.encoding = r.apparent_encoding  # kodowanie polskich znaków
        data = r.json()
        return data

    def extract_region(self, data):
        data = data["result"]
        regions = [reg["code"] for reg in data]
        if self.__region_id not in regions:
            raise ValueError(f"Region {reg} not found, possible regions: {regions}")
        reg_data = data[regions.index(self.__region_id)]

        return reg_data

    def process(self, data):
        alert_level = data["alert_level"]
        forecast_now = data["forecast_now"]
        forecast_next = data["forecast_next"]

        return [alert_level, forecast_now, forecast_next]

    def process_time(self, data):
        months = {
            1: " stycznia ",
            2: " lutego ",
            3: " marca ",
            4: " kwietnia ",
            5: " maja ",
            6: " czerwca ",
            7: " lipca ",
            8: " sierpnia ",
            9: " wrzesnia ",
            10: " pazdziernika ",
            11: " listopada ",
            12: " grudnia ",
        }
        from_str = data["valid_from"]
        to_str = data["valid_to"]


        od_date = datetime.strptime(from_str, "%Y-%m-%d %H:%M:%S")
        do_date = datetime.strptime(to_str, "%Y-%m-%d %H:%M:%S")

        if od_date.date() == do_date.date():
            od_text = "".join([od_date.strftime("%H"), "_00 "])
        else:
            od_text = "".join(
                [
                    od_date.strftime("%H"),
                    "_00 ",
                    str(od_date.day),
                    "-go",
                    months[od_date.month],
                    str(od_date.year),
                ]
            )
        do_text = "".join(
            [
                do_date.strftime("%H"),
                "_00 ",
                str(do_date.day),
                "-go",
                months[do_date.month],
                str(do_date.year),
            ]
        )

        return [od_text, do_text]

    def convertNumbers(self, text):
        text = text.split()
        text_new = []
        for t in text:
            try:
                text_new.append(self.__language.read_number(int(t)))
            except ValueError:
                text_new.append(t)
        return " ".join(text_new)

    def say_data(self, text):
        frazy = {
            "°C": " stopni_celsjusza",
            ", ": " ",
            " -": " minus ",
        }
        frazy_regularne = [
            "w skali B",
            "w porywach",
            "w części",
            "w nocy",
            "w rejonie",
            "stan morza",
            "temperatura około",
            "przelotny deszcz",
            "wiatr z kierunków",
            "deszcz ze śniegiem",
            "krupa śnieżna",
            "zatoki gdańskiej",
            "zatoki pomorskiej",
            "możliwe burze",
            "brak danych",
            "dobra do umiarkowanej",
            "dobra do słabej",
            "umiarkowana do słabej",
            "ryzyko oblodzenia statków",
            "przelotne opady deszczu",
            "przelotne opady",
            "opady deszczu",
            "temperatura powietrza",
            "w cyrkulacji",
            "z kierunków",
            "w deszcz",
            "w czasie burz",
            "deszczu ze śniegiem",
            "lokalne burze",
            "lokalne mgły",
            "śnieg z deszczem",
            "burzowe porywy wiatru",
            "z przewagą",
            "z sektora"
        ]

        # wymowa temperatury
        text = text.split()
        for i, t in enumerate(text):
            if "°C" in t:
                t = t.replace("°C", "")
                t = t.replace(".", "")
                t = t.replace(",", "")
                if t.startswith('-') and t[1:].isdigit() or t.isdigit():
                    if text[i-1] in ["od", "do"]:
                        text[i] = self.__language.read_higher_degree(int(t), ["stopnia_Celsjusza", "stopni_Celsjusza"])
                    else:
                        text[i] = self.__language.read_temperature(int(t))
                else:
                    self.__logger.warning(f"Unable to convert temperature: \'{t}\' is not a number, skipping...")
        text = " ".join(text)

        for i in frazy:
            try:
                text = text.replace(i, frazy[i])
            except KeyError:
                pass

        text = text.lower()
        for i in sorted(frazy_regularne, key=lambda x: (len(x.split())))[::-1]:
            try:
                fraza = i.replace(" ", "_").lower()
                text = text.replace(i.lower(), fraza)
            except KeyError:
                pass

        text = self.TrimPl(text)

        text = self.convertNumbers(text)

        return text

    def get_data(self):
        self.__logger.info("::: Pobieranie komunikatu dla bałtyku...")
        data = self.request(self.__service_url)
        self.__logger.info("::: Przetwarzanie danych...")
        data_reg = self.extract_region(data)
        datap = self.process(data_reg)
        time = self.process_time(data_reg)
        message = " ".join(
            ["komunikat_na_obszar", "".join(["baltyk_", self.__region_id]), ""]
        )
        message += " ".join(["waz_ny_od_godziny", time[0], "do", time[1], "_ "])
        message += "".join(["baltyk_alert_", datap[0], " _ "])
        message += self.say_data(datap[1])
        if datap[2] == "Wiatr w skali B.":
            self.__logger.warn("Brak danych prognozy na kolejne 12h")
        else:
            message += " _ prognoza_orientacyjna_12 _ "
            message += self.say_data(datap[2])
        return(
            {
                "message": message,
                "source": "baltyk_imgw",
            }
        )