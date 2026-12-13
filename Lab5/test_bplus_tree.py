import random
import unittest

from bplus_tree import ДеревоБПлюс, Запис, кодувати


# Еталонний порядок задаємо окремо від функції кодування.
ЛІТЕРИ = "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя"
ІМЕНА = [а + б for а in "АБ" for б in ЛІТЕРИ]


class ТестиДерева(unittest.TestCase):
    def setUp(self):
        self.дерево = ДеревоБПлюс()

    def перевірити(self):
        """Обходимо дерево через дітей і звіряємо результат із ланцюжком листків."""
        листки = []
        глибини = set()

        def обхід(вузол, рівень):
            self.assertLessEqual(рівень, 3)
            self.assertEqual(вузол.ключі, sorted(set(вузол.ключі)))
            self.assertLessEqual(len(вузол.ключі), 3)
            if вузол.діти:
                self.assertEqual(вузол.записи, [])
                self.assertIn(len(вузол.діти), (2, 3, 4))
                межі = [обхід(дитина, рівень + 1) for дитина in вузол.діти]
                self.assertEqual(вузол.ключі, [межа[0] for межа in межі[1:]])
                for ліва, права in zip(межі, межі[1:]):
                    self.assertLess(ліва[1], права[0])
                return межі[0][0], межі[-1][1]

            листки.append(вузол)
            глибини.add(рівень)
            if рівень > 1:
                self.assertGreaterEqual(len(вузол.ключі), 2)
            self.assertEqual(len(вузол.ключі), len(вузол.записи))
            for ключ, група in zip(вузол.ключі, вузол.записи):
                self.assertTrue(група)
                self.assertEqual(len({р.телефон for р in група}), len(група))
                for запис in група:
                    self.assertEqual(кодувати(запис.імя), ключ)
            if вузол.ключі:
                return вузол.ключі[0], вузол.ключі[-1]

        обхід(self.дерево.корінь, 1)
        self.assertEqual(len(глибини), 1)
        for і, листок in enumerate(листки):
            self.assertIs(листок.попередній, листки[і - 1] if і else None)
            self.assertIs(листок.наступний, листки[і + 1] if і + 1 < len(листки) else None)
        return глибини.pop()

    def заповнити(self, номери):
        for і in номери:
            self.assertTrue(self.дерево.вставити(ІМЕНА[і], str(і)))
            self.перевірити()

    def test_абетка(self):
        for код, літера in enumerate(ЛІТЕРИ, 3):
            self.assertEqual(кодувати(літера), код * 100 ** 31)
        self.assertEqual(кодувати(" Мар’яна "), кодувати("МАР'ЯНА"))
        self.assertEqual(кодувати("Марʼяна"), кодувати("мар'яна"))
        self.assertEqual(кодувати("І\u0308"), кодувати("ї"))
        self.assertLess(кодувати("Іван"), кодувати("Іванна"))
        self.assertLess(кодувати("Анна-Марія"), кодувати("Аннабель"))
        self.assertLess(кодувати("а" * 32), кодувати("а" * 31 + "б"))

    def test_неправильні_дані(self):
        for імя in ("", " ", "а" * 33, "Іван1", "Ivan", "Ан на", "-А", "А'", "А-'я"):
            with self.subTest(імя=імя), self.assertRaises(ValueError):
                self.дерево.вставити(імя, "123")
        with self.assertRaises(ValueError):
            self.дерево.вставити("Анна", "  ")
        self.assertEqual(self.дерево.усі(), [])

    def test_дублікати(self):
        д = self.дерево
        self.assertTrue(д.вставити("Іван", "001"))
        self.assertFalse(д.вставити(" іван ", "001"))
        self.assertTrue(д.вставити("Іван", "+380"))
        self.assertEqual(д.знайти("ІВАН"), [Запис("Іван", "001"), Запис("Іван", "+380")])
        self.assertFalse(д.видалити("Іван", "002"))
        self.assertTrue(д.видалити("Іван", "001"))
        self.assertEqual(д.знайти("Іван"), [Запис("Іван", "+380")])
        self.assertTrue(д.видалити("Іван", "+380"))
        self.assertEqual(д.усі(), [])

    def test_відсутні_записи(self):
        д = self.дерево
        self.assertFalse(д.видалити("Анна", "0"))
        self.assertEqual(д.менші("Анна"), [])
        self.assertEqual(д.більші("Анна"), [])
        self.заповнити(range(0, 24, 2))
        до = д.усі()
        self.assertFalse(д.видалити(ІМЕНА[9], "9"))
        self.assertEqual(д.знайти(ІМЕНА[9]), [])
        self.assertEqual(д.менші(ІМЕНА[9]), до[:5])
        self.assertEqual(д.більші(ІМЕНА[9]), до[5:])
        self.assertEqual(д.усі(), до)
        self.перевірити()

    def test_перерозподіл_листків(self):
        for номери, видалити in [([0, 1, 2, 3, 4], 0), ([1, 2, 3, 4, 0], 4)]:
            self.дерево = ДеревоБПлюс()
            self.заповнити(номери)
            self.дерево.видалити(ІМЕНА[видалити], str(видалити))
            self.перевірити()
            self.assertEqual([len(в.ключі) for в in self.дерево.корінь.діти], [2, 2])

    def test_перерозподіл_внутрішніх(self):
        for номери, видалення in [(range(10), [0]), (range(11, -1, -1), [11, 9, 8])]:
            self.дерево = ДеревоБПлюс()
            self.заповнити(номери)
            for і in видалення:
                self.assertTrue(self.дерево.видалити(ІМЕНА[і], str(і)))
                self.перевірити()
            self.assertEqual([len(в.діти) for в in self.дерево.корінь.діти], [2, 2])

    def test_злиття_і_скорочення(self):
        self.заповнити(range(16))
        рівні = [self.перевірити()]
        for і in range(16):
            self.assertTrue(self.дерево.видалити(ІМЕНА[і], str(і)))
            висота = self.перевірити()
            if висота != рівні[-1]:
                рівні.append(висота)
        self.assertEqual(рівні, [3, 2, 1])
        self.assertEqual(self.дерево.усі(), [])
        self.заповнити(range(4))

    def test_переповнення_однієї_гілки(self):
        self.заповнити(range(21))
        д = self.дерево
        до = д.усі()
        with self.assertRaises(OverflowError):
            д.вставити(ІМЕНА[21], "21")
        self.assertEqual(д.усі(), до)
        self.перевірити()
        # У першому листку ще можна розмістити один ключ.
        self.assertTrue(д.вставити("А", "000"))
        self.assertEqual(д.усі(), [Запис("А", "000")] + до)
        self.перевірити()

    def test_повне_дерево(self):
        # Залишаємо проміжки для розбиття лівих гілок, потім заповнюємо листки.
        self.заповнити([0, 1, 3, 4, 12, 13, 15, 16, 24, 25, 27, 28,
                        36, 37, 39, 40, 42, 43, 45, 46])
        self.заповнити([6, 7, 9, 10, 18, 19, 21, 22, 30, 31, 33, 34])
        self.заповнити(range(2, 48, 3))
        д = self.дерево
        до = д.усі()
        self.assertEqual(len(до), 48)
        with self.assertRaises(OverflowError):
            д.вставити(ІМЕНА[48], "48")
        self.assertEqual(д.усі(), до)
        self.assertTrue(д.вставити(ІМЕНА[47], "000"))
        self.assertEqual(len(д.усі()), 49)
        self.перевірити()

    def test_випадкові_операції(self):
        for початок in range(10):
            генератор = random.Random(початок)
            self.дерево = д = ДеревоБПлюс()
            # Ключ еталона — позиція імені у списку за абеткою.
            еталон = {}
            for крок in range(500):
                і = генератор.randrange(40)
                імя = ІМЕНА[і]
                телефон = str(генератор.randrange(2))
                дія = генератор.randrange(5)
                є = телефон in еталон.get(і, [])
                with self.subTest(початок=початок, крок=крок):
                    if дія < 2:
                        try:
                            додано = д.вставити(імя, телефон)
                        except OverflowError:
                            self.assertNotIn(і, еталон)
                            self.assertEqual(self.перевірити(), 3)
                        else:
                            self.assertEqual(додано, not є)
                            if додано:
                                еталон.setdefault(і, []).append(телефон)
                    elif дія < 4:
                        self.assertEqual(д.видалити(імя, телефон), є)
                        if є:
                            еталон[і].remove(телефон)
                            if not еталон[і]:
                                del еталон[і]

                    self.перевірити()
                    пари = [(к, Запис(ІМЕНА[к], т)) for к in sorted(еталон) for т in еталон[к]]
                    self.assertEqual(д.усі(), [р for к, р in пари])
                    self.assertEqual(д.знайти(імя), [р for к, р in пари if к == і])
                    self.assertEqual(д.менші(імя), [р for к, р in пари if к < і])
                    self.assertEqual(д.більші(імя), [р for к, р in пари if к > і])


if __name__ == "__main__":
    unittest.main()
