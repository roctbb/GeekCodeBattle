"""Preserve task-pack languages, including identifiable previously imported packs."""
from alembic import op
import sqlalchemy as sa
import hashlib
import json

revision = '0013_task_languages'
down_revision = '0012_execution_progress'
branch_labels = None
depends_on = None

# Fingerprints of the bundled grade-7 Python tasks. Match the complete task and tests, never infer language from a title.
PYTHON_TASKS = {
    '03f4484a191d4e818be9cba77ba1b10a9ec62d3d5f0c62950c39ef288c7dbef9',
    '08a79f131443a14960501ddd15096d24356d82bdd667ed07a571fcd6ad7033d2',
    '0f4fcc47a88371d920679c91280b004f146808f54f966679353dac370582618a',
    '13ef2fbb4ce04e977cf87af42bf3c7922f6a81bf78440c9951f7aaa6fa39b288',
    '1464f222176d779961d1772c9cc2b134631281bde98ce8b7c4deff7b0ba05104',
    '15df72dfb0334642690d3ab159add5a0698514d396d9da27ca34cd73a35d562f',
    '1af68294f25c7847f1b7afe5f9f10d3a0551cc7504289d7a79d418b793f24935',
    '22dad280df1a0c004e7fd1c14a5698b4b125d49c4f7f886306bc9973f9129d4c',
    '360a0d026d43ef7612f80e9fcad201a130c42b43b5e4550e4a47f1501640ad55',
    '382356e1f16b711befa1640613a9ae57335fc6a406bb2bdb6caccd0fe6fba575',
    '3d7dd1bf8d2e3e095e17384a338ec2e309c851d8f0655b21a815487be88ce115',
    '4840c8314b439d7599803a549ab8cada167043f21be8ce0af75509d7bb618e69',
    '4b3d4ed8a17eff6695ee7c786799cb3bc1d0ff5aa96038e2cd39b196a1c1db25',
    '50c0e28093c01d0197e6e1db59d87e25f33d1dbd7c9105ca6e0a631a55993f2e',
    '560d7e4683999cff73e625159d4e7686a73c48415d10210f765997dded1c9bb5',
    '57691a6f3a789f878cfeada3a308e2ec999db8bf71d8452070316fa5aad9277c',
    '5d55541cd859acf2cf4087affbbef0ab98525483b103448e70a921066e0ec4ad',
    '5efc4bb2367ea0676cb452fe1f78184502b0539db69c78af64a79f72ff7dc06e',
    '7901cea927491bf8ed1c7c48ecfb08157cda44655a4e882e3792c90e439ab5e8',
    '7928cd70a2e4f1e02b5664cbd59d49286da9a73b63478b7d68388f1fb8ec1e62',
    '796096c2781fe6e2cb6dafd48fed9ffaec9729012c48533255e9fa865d7ca1c5',
    '7b1e660e6842deef5b139991f0bafcc8393b08932e06a1570a8f24801523440a',
    '83424001b4de07d5e477de75ae92d60ef908b57baedf14c28f9f36ed1f44a769',
    '8524136bbbcde54405ee52da4e0cbc15a511a7ce6d0c1dfa0e4d190c4a8f18f8',
    '853eb774b59fb69010df5b9614341d9ace406ed2c1effb8a044c8860512fed44',
    '86be542429de0fdbc74f33db654ac844071758c747bdf49197b145794f228199',
    '8e098a4539f11f3fa40dca3e2021796b88a0969391900ddfd75d18680e550206',
    '970e9bbeb6d2daec15efa6815cfb1cdeba7ded58eb9d784b4f276d691839f16f',
    '99a8e4410afcefce005b3116b2135b487b74196bb6b90d490ea4a54e05b4433f',
    '9a6e995d0886c9d3af0006e1e2b3264e2c1174c808f330ed5d86c72d582cad36',
    '9e80589a54edd200ac26d0983dd40cad0718468df9231944b7bd1f599ba74ec2',
    'a17dfb02f02f37bd4d539af9c962544f4f0fd4ac7291bc64152176d27523e670',
    'a5781230ea7680aa0e9feda004ac45c3f7c45db7bae0a6fc22b03fa837b2f7a0',
    'aa03f73011e101de28acfe0b12683f52ea6099a08563d1bae2b95f88bb0565ee',
    'aa118bda71d4f48b692c5c19dd036225612f0267782d8e4ed4c31dac0d20b608',
    'ad35b56f3840558588c51801748842884ee24f9183273169930df5c47c3c8892',
    'ae81cb63f5f9e5a9fa2c459c5583221266d8dd6f64d7529ccbf4f709e5c2c75c',
    'bb112326592f162ad8cfd880c2657b5d26e92acd354673677dca54103ff8ed19',
    'c653316e6c04ba0d075be3d03aca9d10c3bc4d2abb385ad39bd4b138d88af2f1',
    'c841cdefb24bc98145997ee400c4696f37dc418232c1d9a3b3095154ab66418d',
    'ca66f6a9f300ae1d08742c843851da76583d6f6c8398c592eb3e966b500b94b2',
    'cc33828d2f30748fee9b5dab58338a27926b33792e28abe088ace0840f2d3cb4',
    'd9d803d82620763748583c6fdb9d711a03276b50bd4ff2253eb83e54ae74b7fb',
    'e123be732bc76616dd6c8159bdea058efe3586c46d7eb2ee67fa5ab04fea58d4',
    'e2e517c60048448ba52a3a56be34359c6db039678efc0aab8fb3365f71aba584',
    'e79142456bb8b09f1e4dd58062830cce308268d91f18f0a9baa48e20129f20b1',
    'f0c0c8ff797ec8a231e8bc30124a36bd717d42c9676f0018fde08685ceb26639',
    'f148a4a25874f47b6920eaa6506fd7f4d53a427b28ea3b2989580007ef938165',
    'f3fb6f51deba536182b5b20ebe873d12eca1fe20bc53c38338501b5f1eaf99ff',
    'f5109a2ae2debd59a6807ef9e4ff26246a2d44574a2d6a74b710fcb8effe0c8b',
    'f88c0e2b9e5d36cc0983ae67800fd71e9ff648eee925638bf0a28573d9786b56',
}


def upgrade():
    op.add_column('tasks', sa.Column('languages', sa.JSON(), nullable=False,
                                   server_default='["python","cpp"]'))
    table = sa.table('tasks', sa.column('id'), sa.column('title'), sa.column('statement_md'),
                     sa.column('difficulty'), sa.column('check_type'), sa.column('config_json', sa.JSON()), sa.column('languages', sa.JSON()))
    connection = op.get_bind()
    for row in connection.execute(sa.select(table)).mappings().all():
        config = row['config_json'] if isinstance(row['config_json'], dict) else {}
        meta = config.get('_package') if isinstance(config.get('_package'), dict) else {}
        declared = config.get('languages', meta.get('languages'))
        if isinstance(declared, list) and declared and all(isinstance(v, str) and v in {'python', 'cpp'} for v in declared):
            languages = list(dict.fromkeys(declared))
        elif str(config.get('pack_task_id', '')).startswith('grade8-cpp-ch2/'):
            languages = ['cpp']
        else:
            value = {key: row[key] for key in ('title', 'statement_md', 'difficulty', 'check_type')}
            value['config_json'] = {key: value for key, value in config.items() if key not in {'_package', 'languages'}}
            fingerprint = hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            languages = ['python'] if fingerprint in PYTHON_TASKS else ['python', 'cpp']
        connection.execute(table.update().where(table.c.id == row['id']).values(languages=languages))


def downgrade():
    op.drop_column('tasks', 'languages')
