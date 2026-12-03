#!/usr/bin/env python

from setuptools import setup

with open("README.md", "r") as fh:
    long_description = fh.read()

setup(name='pipelinewise-tap-mysql',
      version='1.5.15',
      description='Singer.io tap for extracting data from MySQL & MariaDB - PipelineWise compatible',
      long_description=long_description,
      long_description_content_type='text/markdown',
      author='Wise',
      url='https://github.com/transferwise/pipelinewise-tap-mysql',
      classifiers=[
          'License :: OSI Approved :: GNU Affero General Public License v3',
          'Programming Language :: Python :: 3 :: Only'
      ],
      py_modules=['tap_mysql'],
      install_requires=[
          'pendulum==3.3.0',
          'pipelinewise-singer-python==1.3.0',
          'mysql-replication==1.0.9',
          'tzlocal==5.4.5',
          'pytz>=2020.1,<2021',
          'PyMySQL==1.1.*',
          'plpygis==0.2.1',
          'python-dateutil==2.9.0.post0',
          'six==1.17.0',
          'packaging==26.4'
      ],
      extras_require={
          'test': [
              'pytest>=8,<10',
              'pytest-cov>=5,<8'
          ]
      },
      entry_points='''
          [console_scripts]
          tap-mysql=tap_mysql:main
      ''',
      packages=['tap_mysql', 'tap_mysql.sync_strategies'],
      )
