from analyze import experiment, publish, ROOT

PROJECTS = [
    ('Flask', '49943b5a94413a530761350f04e896f76e8d620e'),
    ('Requests', '76dfda3dbbe33933fa68700320ad889a3b97aa6a'),
]

if __name__ == '__main__':
    samples = []
    for name, rev in PROJECTS:
        slug = name.lower()
        samples.extend(experiment(ROOT.parent/('sample-'+slug), 'src/'+slug, [200,100,50], name, rev))
    publish(samples, ROOT/'demo')
