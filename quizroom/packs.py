"""Built in question packs for quizroom-forge."""

import random

PACKS = {
    "general": {
        "title": "General Knowledge",
        "blurb": "Mixed trivia that everybody argues about.",
        "questions": [
            {"q": "How many continents are there?", "c": ["5", "6", "7", "8"], "a": 2, "e": "Seven: Africa, Antarctica, Asia, Europe, North America, Oceania and South America."},
            {"q": "Which gas do plants take in for photosynthesis?", "c": ["Oxygen", "Nitrogen", "Carbon dioxide", "Hydrogen"], "a": 2, "e": "Plants take in carbon dioxide and give off oxygen."},
            {"q": "How many sides does a dodecagon have?", "c": ["10", "12", "14", "16"], "a": 1, "e": "A dodecagon is a twelve sided polygon. The prefix dodec means twelve."},
            {"q": "Which instrument has 88 keys?", "c": ["Guitar", "Piano", "Violin", "Flute"], "a": 1, "e": "A standard piano has 88 keys, 52 white and 36 black."},
            {"q": "What is the smallest prime number?", "c": ["0", "1", "2", "3"], "a": 2, "e": "Two is the only even prime number and the smallest one."},
            {"q": "Which metal is liquid at room temperature?", "c": ["Lead", "Gold", "Mercury", "Tin"], "a": 2, "e": "Mercury stays liquid between about -39 and 357 degrees Celsius."},
            {"q": "How many players from one team are on the pitch in a football match?", "c": ["9", "10", "11", "12"], "a": 2, "e": "Eleven players, including the goalkeeper."},
            {"q": "In which country would you find the Colosseum?", "c": ["Greece", "Italy", "Spain", "Turkey"], "a": 1, "e": "The Colosseum stands in Rome, Italy."}
        ],
    },
    "science": {
        "title": "Science and Nature",
        "blurb": "Cells, chemistry and the physical world.",
        "questions": [
            {"q": "Which part of the cell is called the powerhouse?", "c": ["The nucleus", "The ribosome", "The mitochondrion", "The vacuole"], "a": 2, "e": "Mitochondria produce most of the cell ATP through respiration."},
            {"q": "What is the chemical symbol for gold?", "c": ["Gd", "Go", "Au", "Ag"], "a": 2, "e": "Au comes from the Latin aurum. Ag is silver."},
            {"q": "Roughly how long does sunlight take to reach the Earth?", "c": ["8 seconds", "30 seconds", "8 minutes", "1 hour"], "a": 2, "e": "About 8 minutes and 20 seconds, which is why the Sun is always a little behind."},
            {"q": "Which blood type is the universal red cell donor?", "c": ["A", "B", "AB", "O"], "a": 3, "e": "Type O negative red cells carry no A, B or Rh markers."},
            {"q": "What is the largest planet in the Solar System?", "c": ["Saturn", "Jupiter", "Neptune", "Earth"], "a": 1, "e": "Jupiter is more than twice as massive as all the other planets combined."},
            {"q": "What does a thermometer measure?", "c": ["Pressure", "Humidity", "Temperature", "Wind speed"], "a": 2, "e": "Temperature, in degrees Celsius or Fahrenheit."},
            {"q": "Which gas makes up most of the Earth atmosphere?", "c": ["Oxygen", "Nitrogen", "Argon", "Carbon dioxide"], "a": 1, "e": "Nitrogen is about 78 percent of the air."},
            {"q": "What is the hardest natural substance?", "c": ["Gold", "Iron", "Diamond", "Quartz"], "a": 2, "e": "Diamond tops the Mohs hardness scale at 10."}
        ],
    },
    "history": {
        "title": "History",
        "blurb": "Dates and people worth remembering.",
        "questions": [
            {"q": "In which year did the Berlin Wall fall?", "c": ["1987", "1989", "1991", "1993"], "a": 1, "e": "The wall came down on 9 November 1989 and Germany reunited in 1990."},
            {"q": "Who was the first President of the United States?", "c": ["Thomas Jefferson", "John Adams", "George Washington", "Benjamin Franklin"], "a": 2, "e": "Washington took office in 1789 and served two terms."},
            {"q": "The rock cut city of Petra is in which modern country?", "c": ["Egypt", "Jordan", "Greece", "Turkey"], "a": 1, "e": "Petra sits in southern Jordan and was built by the Nabataeans."},
            {"q": "Which civilisation built Machu Picchu?", "c": ["The Aztecs", "The Maya", "The Incas", "The Romans"], "a": 2, "e": "The Incas built it in the 15th century in the Andes."},
            {"q": "How many years did the Hundred Years War last?", "c": ["50", "75", "100", "116"], "a": 3, "e": "It ran from 1337 to 1453, which is 116 years."},
            {"q": "Which ship carried the Pilgrims to America in 1620?", "c": ["The Santa Maria", "The Mayflower", "The Golden Hind", "The Endeavour"], "a": 1, "e": "The Mayflower made the crossing and its passengers founded Plymouth."},
            {"q": "Who wrote The Republic?", "c": ["Aristotle", "Plato", "Socrates", "Herodotus"], "a": 0, "e": "Aristotle wrote it around 380 BC."},
            {"q": "In which century was the Magna Carta sealed?", "c": ["12th", "13th", "14th", "15th"], "a": 1, "e": "King John sealed it in 1215, in the 13th century."}
        ],
    },
    "geography": {
        "title": "Geography",
        "blurb": "Capitals, rivers and borders.",
        "questions": [
            {"q": "What is the capital of Australia?", "c": ["Sydney", "Melbourne", "Canberra", "Perth"], "a": 2, "e": "Canberra was built as a compromise between Sydney and Melbourne."},
            {"q": "Which is the longest river in South America?", "c": ["The Orinoco", "The Paraguay", "The Amazon", "The Magdalena"], "a": 2, "e": "The Amazon runs about 6,400 km from the Andes to the Atlantic."},
            {"q": "What is the largest desert on Earth?", "c": ["The Gobi", "The Sahara", "Antarctica", "The Arabian"], "a": 2, "e": "Antarctica is a polar desert and by far the biggest."},
            {"q": "Which mountain range separates Europe from Asia?", "c": ["The Alps", "The Urals", "The Carpathians", "The Caucasus"], "a": 1, "e": "The Urals run north south through Russia and are the usual divide."},
            {"q": "What is the smallest country in the world by area?", "c": ["Monaco", "Vatican City", "San Marino", "Liechtenstein"], "a": 1, "e": "Vatican City covers about 0.49 square kilometres."},
            {"q": "Which sea sits between Europe and Africa?", "c": ["The Baltic", "The Adriatic", "The Mediterranean", "The Aegean"], "a": 2, "e": "The Mediterranean separates the two continents."},
            {"q": "What is the capital of Canada?", "c": ["Toronto", "Vancouver", "Montreal", "Ottawa"], "a": 3, "e": "Ottawa was chosen by Queen Victoria in 1857."},
            {"q": "Which ocean is the deepest?", "c": ["The Atlantic", "The Indian", "The Pacific", "The Southern"], "a": 2, "e": "The Pacific holds the Mariana Trench, the deepest point on Earth."}
        ],
    },
    "tech": {
        "title": "Tech and Computing",
        "blurb": "Protocols, hardware and the odd bit of history.",
        "questions": [
            {"q": "What does CPU stand for?", "c": ["Central Process Unit", "Central Processing Unit", "Computer Personal Unit", "Control Processing Utility"], "a": 1, "e": "The CPU executes the instructions of a program."},
            {"q": "How many bits are in a byte?", "c": ["4", "8", "16", "32"], "a": 1, "e": "One byte is eight bits, which is one readable character in ASCII."},
            {"q": "What does HTTP stand for?", "c": ["HyperText Transfer Protocol", "High Transfer Text Process", "Hyperlink Transmission Type Protocol", "HyperText Transfer Process"], "a": 0, "e": "The protocol used to move pages between a browser and a server."},
            {"q": "Who invented the World Wide Web?", "c": ["Tim Berners-Lee", "Marc Andreessen", "Alan Turing", "Vint Cerf"], "a": 0, "e": "Berners-Lee proposed it at CERN in 1989."},
            {"q": "What does DNS stand for?", "c": ["Data Network Service", "Domain Name System", "Digital Network Server", "Direct Name Search"], "a": 1, "e": "It turns names like example.com into IP addresses."},
            {"q": "Which protocol encrypts web traffic, the S in HTTPS?", "c": ["SSH", "TLS", "SMTP", "SNMP"], "a": 1, "e": "TLS secures the connection between browser and server."},
            {"q": "What is the default port for plain HTTP?", "c": ["21", "22", "80", "443"], "a": 2, "e": "Port 80 for HTTP and 443 for HTTPS."},
            {"q": "Which sort algorithm is guaranteed O(n log n) and stable?", "c": ["Quicksort", "Merge sort", "Bubble sort", "Selection sort"], "a": 1, "e": "Merge sort splits and merges, keeping equal elements in order."}
        ],
    },
    "food": {
        "title": "Food and Drink",
        "blurb": "Pantry, plate and pub trivia.",
        "questions": [
            {"q": "Which fruit has its seeds on the outside?", "c": ["Strawberry", "Apple", "Orange", "Grape"], "a": 0, "e": "The tiny yellow seeds on a strawberry are achenes, each one a tiny fruit."},
            {"q": "What is the main ingredient in guacamole?", "c": ["Avocado", "Tomato", "Cucumber", "Lime"], "a": 0, "e": "Avocado gives the dish its name: guacamole means avocado paste."},
            {"q": "Which spice is the most expensive by weight?", "c": ["Saffron", "Vanilla", "Cardamom", "Cinnamon"], "a": 0, "e": "Saffron threads must be hand picked from the crocus flower."},
            {"q": "How many cups are in a US quart?", "c": ["2", "3", "4", "5"], "a": 2, "e": "A quart is four cups, and two quarts make a gallon."},
            {"q": "Which grain feeds the largest share of the world population?", "c": ["Wheat", "Rice", "Maize", "Barley"], "a": 1, "e": "Rice is the staple for roughly half the world."},
            {"q": "What does al dente literally mean?", "c": ["To the tooth", "In the pot", "Slowly cooked", "Well done"], "a": 0, "e": "It comes from Italian and describes pasta with a firm bite."},
            {"q": "Which cheese belongs on a Margherita pizza?", "c": ["Cheddar", "Mozzarella", "Parmesan", "Gouda"], "a": 1, "e": "Mozzarella, and buffalo mozzarella for the classic version."},
            {"q": "Which process turns grape juice into wine?", "c": ["Distillation", "Fermentation", "Curing", "Pressing"], "a": 1, "e": "Yeast converts the sugars into alcohol and carbon dioxide."}
        ],
    },
}


def get_pack(name):
    """Return a copy of the questions in one named pack."""
    pack = PACKS.get(str(name or "").strip())
    if not pack:
        return []
    return [dict(item) for item in pack["questions"]]


def mixed(count, rng=None):
    """Return a random draw of questions across every pack."""
    rng = rng or random.SystemRandom()
    pool = []
    for pack in PACKS.values():
        pool.extend(dict(item) for item in pack["questions"])
    rng.shuffle(pool)
    return pool[: max(1, int(count))]


def list_packs():
    """Summarise the packs for the UI."""
    return [
        {"key": key, "title": pack["title"], "blurb": pack["blurb"], "count": len(pack["questions"])}
        for key, pack in PACKS.items()
    ]
