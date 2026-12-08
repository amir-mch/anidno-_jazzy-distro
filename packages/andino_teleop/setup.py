from setuptools import find_packages, setup

package_name = 'andino_teleop'

setup(
    name=package_name,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Amir',
    maintainer_email='amir.mooch.s83@gmail.com',
    description='Keyboard and Gazebo KeyPublisher teleoperation for Andino in ROS 2 Jazzy',
    license='BSD-3-Clause',
    entry_points={
        'console_scripts': [
            'keyboard_teleop = andino_teleop.keyboard_teleop:main',
            'gz_keyboard_teleop = andino_teleop.gz_keyboard_teleop:main',
        ],
    },
)
