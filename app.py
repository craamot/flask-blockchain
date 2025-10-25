from flask import Flask, render_template, request, jsonify
import hashlib, json, time, requests
from datetime import datetime

app = Flask(__name__)

# ------------------------------
# CLASS BLOCK DAN BLOCKCHAIN
# ------------------------------
class Block:
    def __init__(self, index, transactions, timestamp, previous_hash=''):
        self.index = index
        self.transactions = transactions
        self.timestamp = timestamp
        self.previous_hash = previous_hash
        self.nonce = 0
        self.hash = self.calculate_hash()

    def calculate_hash(self):
        block_string = json.dumps({
            'index': self.index,
            'transactions': self.transactions,
            'timestamp': self.timestamp,
            'previous_hash': self.previous_hash,
            'nonce': self.nonce
        }, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def mine_block(self, difficulty):
        while self.hash[:difficulty] != '0' * difficulty:
            self.nonce += 1
            self.hash = self.calculate_hash()


class Blockchain:
    def __init__(self):
        self.chain = [self.create_genesis_block()]
        self.difficulty = 3

    def create_genesis_block(self):
        return Block(0, [{"info": "Genesis Block"}], time.time(), "0")

    def get_latest_block(self):
        return self.chain[-1]

    def add_block(self, new_block):
        new_block.previous_hash = self.get_latest_block().hash
        new_block.mine_block(self.difficulty)
        self.chain.append(new_block)

    def is_chain_valid(self):
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]
            if current.hash != current.calculate_hash():
                return False
            if current.previous_hash != previous.hash:
                return False
        return True


# ------------------------------
# INISIALISASI BLOCKCHAIN
# ------------------------------
my_chain = Blockchain()
peers = set()  # daftar node lain


# ------------------------------
# ROUTE WEB
# ------------------------------
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/mine', methods=['POST'])
def mine_block():
    data = request.json
    pengirim = data.get('pengirim')
    penerima = data.get('penerima')
    jumlah = data.get('jumlah')

    new_block = Block(
        len(my_chain.chain),
        [{
            "pengirim": pengirim,
            "penerima": penerima,
            "jumlah": jumlah,
            "waktu": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }],
        time.time()
    )
    my_chain.add_block(new_block)

    # Sebarkan ke semua node lain
    for node in peers:
        try:
            requests.get(f"{node}/replace_chain")
        except:
            continue

    return jsonify({"message": f"✅ Blok #{new_block.index} berhasil ditambang!"})


@app.route('/chain', methods=['GET'])
def get_chain():
    chain_data = []
    for block in my_chain.chain:
        chain_data.append({
            'index': block.index,
            'transactions': block.transactions,
            'timestamp': datetime.fromtimestamp(block.timestamp).strftime("%Y-%m-%d %H:%M:%S"),
            'nonce': block.nonce,
            'hash': block.hash,
            'previous_hash': block.previous_hash
        })
    return jsonify(chain_data)


# ------------------------------
# NODE DAN KONEKSI ANTAR NODE
# ------------------------------
@app.route('/connect_node', methods=['POST'])
def connect_node():
    nodes = request.get_json().get('nodes')
    if nodes is None:
        return "Tidak ada node", 400
    for node in nodes:
        peers.add(node)
    return jsonify({"message": "Node berhasil ditambahkan", "total_nodes": list(peers)}), 200


@app.route('/replace_chain', methods=['GET'])
def replace_chain():
    global my_chain
    longest_chain = None
    max_length = len(my_chain.chain)

    for node in peers:
        try:
            response = requests.get(f'{node}/chain')
            if response.status_code == 200:
                chain_data = response.json()
                length = len(chain_data)
                if length > max_length and is_chain_valid_remote(chain_data):
                    max_length = length
                    longest_chain = chain_data
        except:
            continue

    if longest_chain:
        new_chain = []
        for data in longest_chain:
            block = Block(
                data['index'],
                data['transactions'],
                time.mktime(datetime.strptime(data['timestamp'], "%Y-%m-%d %H:%M:%S").timetuple()),
                data['previous_hash']
            )
            block.nonce = data['nonce']
            block.hash = data['hash']
            new_chain.append(block)
        my_chain.chain = new_chain
        return jsonify({"message": "🔄 Rantai diganti dengan versi lebih panjang!"}), 200
    else:
        return jsonify({"message": "✅ Rantai sudah versi terbaru."}), 200


def is_chain_valid_remote(chain_data):
    for i in range(1, len(chain_data)):
        current = chain_data[i]
        previous = chain_data[i - 1]
        recalculated_hash = hashlib.sha256(json.dumps({
            'index': current['index'],
            'transactions': current['transactions'],
            'timestamp': current['timestamp'],
            'previous_hash': current['previous_hash'],
            'nonce': current['nonce']
        }, sort_keys=True).encode()).hexdigest()
        if current['hash'] != recalculated_hash or current['previous_hash'] != previous['hash']:
            return False
    return True


# ------------------------------
# JALANKAN SERVER
# ------------------------------
if __name__ == '__main__':
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)


